from language.types import FunctionRefType, NoneType, Type
from utils.errors import *
from semantic.symbol_types import Symbol
from .context import QueryContext
from .keys import QueryKey, QueryResult, TypeVar, FunctionRefTypeVar, QueryKind
from .query import QueryState
from ..inference.solver import ConstraintSolver


class QueryCycleError(NidavellirInternalError):
    pass


class QueryEngine:
    def __init__(self, ctx):
        self.ctx = ctx
        self.table = ctx["symbol_table"]

        self.qcontext = QueryContext()
        self.solver = ConstraintSolver()
        self.registry = {}
        self._cycle_vars = {}

        self._type_var_counter = 0

    def get_symbol(self, id):
        symbol = self.table.lookup_symbol_id(id)
        return symbol

    def register_processor(self, kind, processor):
        self.registry[kind] = processor

    def add_equality(self, left, right, line=None):
        self.solver.add_equality(left, right, line)

    def add_operator(self, op, left, right, result, line=None):
        self.solver.add_operator(op, left, right, result, line)

    def add_member_access(self, target, name, result, line=None):
        self.solver.add_member_access(target, name, result, line)

    def create_type_var(self, name=None, line=None):
        self._type_var_counter += 1
        return TypeVar(id=self._type_var_counter, name=name, line=line)

    def create_function_ref_var(
        self, name=None, line=None, args_type=None, return_type=None
    ):
        self._type_var_counter += 1

        return FunctionRefTypeVar(
            id=self._type_var_counter,
            name=name,
            line=line,
            args_type=args_type,
            return_type=return_type,
        )

    def __call__(self, key: QueryKey):
        return self.execute(key)

    def execute(self, key: QueryKey):
        if (cached := self.qcontext.cache_read(key)) is not None:
            return cached

        state = self.qcontext.get_state(key)
        if state == QueryState.COMPUTING:
            # Recursive query (self/mutual calls): prefer the partial
            # result published for this key, else one shared TypeVar per
            # key; equalities from the unwinding resolvers connect it to
            # the real result type in the solver.
            if (partial := self.qcontext.partial_read(key)) is not None:
                return partial

            var = self._cycle_vars.get(key)

            if var is None:
                symbol = self.get_symbol(key.target_id)
                line = getattr(getattr(symbol, "ast_node", None), "line", None)
                var = self.create_type_var(name=f"cycle_{key.target_id}", line=line)
                self._cycle_vars[key] = var

            return QueryResult(type=var)

        if state == QueryState.FAILED:
            return QueryResult(error=NidavellirInternalError(f"Query '{key}' failed"))

        processor = self.registry.get(key.kind)

        if processor is None:
            raise NidavellirInternalError(f"No processor for query kind '{key.kind}'")

        self.qcontext.set_state(key, QueryState.COMPUTING)

        try:
            result = processor(self, key)
            if not isinstance(result, QueryResult):
                raise NidavellirInternalError(
                    f"Processor for '{key.kind}' must return QueryResult : {result}"
                )
        except QueryCycleError as e:
            self.qcontext.set_state(key, QueryState.FAILED)
            raise e
        except Exception as e:
            self.qcontext.set_state(key, QueryState.FAILED)
            return QueryResult(error=e)

        self.qcontext.cache_write(key, result)

        self.qcontext.set_state(key, QueryState.RESOLVED)

        return result

    def function_signature(self, symbol):
        """The function's ``FunctionRefType``, built (once) from fresh
        TypeVars and published as a partial result so recursive and
        mutually recursive references resolve against it."""
        key = QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=symbol.node_id)

        if (partial := self.qcontext.partial_read(key)) is not None:
            return partial.type

        ret_type = symbol.type

        if isinstance(ret_type, FunctionRefType):
            ret_type = ret_type.return_type
        elif ret_type is None:
            ret_type = symbol.type = self.create_type_var(
                name=f"fn_{symbol.node_id}",
                line=getattr(symbol.ast_node, "line", None),
            )

        arg_types = []

        for arg in symbol.args:
            if arg.type is None:
                arg.type = self.create_type_var(
                    name=f"fn_arg_{arg.node_id}",
                    line=getattr(arg.ast_node, "line", None),
                )

            arg_types.append(arg.type)

        if (
            isinstance(ret_type, Type)
            and not ret_type.is_user_defined
            and not symbol.returned
        ):
            ret_type = NoneType()

        sig = FunctionRefType(
            return_type=ret_type,
            args_type=arg_types,
            is_user_defined=True,
            function_id=symbol.node_id,
        )
        self.qcontext.partial_write(key, QueryResult(type=sig))

        return sig

    def finalize_symbol(self, symbol):
        if hasattr(symbol, "node_id") and symbol.node_id is not None:
            result = self.execute(
                QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=symbol.node_id)
            )
            if result.ok and result.type is not None:
                final = self.finalize_type(result.type)
                if not isinstance(final, TypeVar):
                    symbol.type = final

    def finalize_type(self, typ):
        return self.solver.finalize(typ)

    def solve(self):
        self.solver.solve()
        for key in list(self.qcontext.cache.keys()):
            cached = self.qcontext.cache_read(key)
            if cached is not None and cached.ok and cached.type is not None:
                final = self.finalize_type(cached.type)
                if not isinstance(final, TypeVar):
                    cached.type = final
