from utils.errors import *
from semantic.symbol_types import Symbol
from .context import QueryContext
from .keys import QueryKey, QueryResult, TypeVar, QueryKind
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

    def create_type_var(self, name=None):
        self._type_var_counter += 1
        return TypeVar(id=self._type_var_counter, name=name)

    def __call__(self, key: QueryKey):
        return self.execute(key)

    def execute(self, key: QueryKey):
        if (cached := self.qcontext.cache_read(key)) is not None:
            return cached

        state = self.qcontext.get_state(key)
        if state == QueryState.COMPUTING:
            raise QueryCycleError(
                f"Query cycle detected for {key.kind} " f"(id={key.id})"
            )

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
            raise
            return QueryResult(error=e)

        self.qcontext.cache_write(key, result)

        self.qcontext.set_state(key, QueryState.RESOLVED)

        return result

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
