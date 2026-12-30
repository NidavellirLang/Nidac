from utils.errors import *
from ..query import (
    QueryResult,
    QueryKind,
    QueryKey,
    TypeVar,
    FunctionRefTypeVar,
    QueryCycleError,
)
from language.magics import MagicKind
from language.types import *
from language.binaryops import BinaryOp
from semantic.symbol_types import *


class ExpressionResolver:
    IGNORED = (IdentifierSymbol, PassSymbol, GlobalAccessSymbol, IntrinsicVarSymbol)

    def NumberSymbol(self, engine, symbol):
        if isinstance(symbol.value, bool):
            raise NidavellirInternalError("Invalid number symbol")

        if isinstance(symbol.value, int):
            return QueryResult(type=IntType())

        if isinstance(symbol.value, float):
            return QueryResult(type=FloatType())

        raise NidavellirInternalError(
            f"Unsupported expression: {type(symbol).__name__}",
            line=symbol.ast_node.line,
        )

    def StringSymbol(self, engine, symbol):
        return QueryResult(type=StringType())

    def BooleanSymbol(self, query, symbol):
        return BooleanType()

    def DeclareSymbol(self, query, symbol):
        annotated = symbol.type is not None

        if symbol.type is None:
            symbol.type = query.create_type_var(
                name=f"decl_{symbol.node_id}", line=symbol.ast_node.line
            )

        declared = symbol.type

        value = getattr(symbol, "value", None)
        if value is not None and value.node_id is not None:
            result = query(
                QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=value.node_id)
            )
            if not result.ok:
                raise result.error

            query.add_equality(declared, result.type, line=symbol.ast_node.line)

            # An explicit annotation is the variable's type; returning the
            # initializer's type would silently overwrite it downstream.
            return QueryResult(type=declared if annotated else result.type)

        return declared

    def AssignSymbol(self, query, symbol):
        if symbol.declared is not None:
            declared = symbol.declared
            declared_result = query(
                QueryKey(
                    kind=QueryKind.TYPE_OF_EXPRESSION,
                    target_id=declared.node_id,
                )
            )

            if not declared_result.ok:
                raise declared_result.error

            # Prefer the declared symbol's own type (TypeVar for inferred
            # decls): it carries the declaration line, unlike the value
            # type DeclareSymbol returns.
            declared_type = (
                declared.type if declared.type is not None else declared_result.type
            )
        else:
            declared_type = self._query_type(query, symbol.target.node_id)

        if symbol.value is not None:
            value_type = self._query_type(query, symbol.value.node_id)
            query.add_equality(
                declared_type,
                value_type,
                line=symbol.ast_node.line,
            )

        if symbol.type is None:
            symbol.type = query.create_type_var(
                name=f"assign_{symbol.node_id}", line=symbol.ast_node.line
            )

        query.add_equality(
            declared_type,
            symbol.type,
            line=symbol.ast_node.line,
        )

        return QueryResult(type=declared_type)

    _ARITH_OPS = (BinaryOp.ADD, BinaryOp.SUB, BinaryOp.MUL, BinaryOp.DIV, BinaryOp.MOD)
    _LOGIC_OPS = (BinaryOp.AND, BinaryOp.OR)

    def BinaryOpSymbol(self, query, symbol):
        if symbol.type is None:
            symbol.type = query.create_type_var(
                name=f"binop_{symbol.node_id}", line=symbol.ast_node.line
            )

        sym_type = symbol.type
        left = query(
            QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=symbol.left.node_id)
        )
        right = query(
            QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=symbol.right.node_id)
        )

        left_type = left.type
        right_type = right.type
        if left_type is None or right_type is None:
            raise left.error or right.error

        op = symbol.op

        if op in BinaryOp.compare_ops():
            return BooleanType()
        if op in self._LOGIC_OPS:
            return BooleanType()
        if op in self._ARITH_OPS:
            result_tv = query.create_type_var(
                name=f"arith_{symbol.node_id}", line=symbol.ast_node.line
            )
            query.add_operator(
                op, left_type, right_type, result_tv, line=symbol.ast_node.line
            )
            query.add_equality(sym_type, result_tv, line=symbol.ast_node.line)
            return result_tv

        query.add_equality(sym_type, left.type, line=symbol.ast_node.line)
        query.add_equality(sym_type, right.type, line=symbol.ast_node.line)

        return QueryResult(type=left.type, error=right.error)

    def ReturnSymbol(self, query, symbol):
        if symbol.value is not None:
            return query(
                QueryKey(
                    kind=QueryKind.TYPE_OF_EXPRESSION, target_id=symbol.value.node_id
                )
            )

        return NoneType()

    def FunctionSymbol(self, query, symbol):
        sig = query.function_signature(symbol)
        ret_type = sig.return_type

        for ret in symbol.returned:
            val_result = query(
                QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=ret.node_id)
            )
            if not val_result.ok:
                if isinstance(val_result.error, QueryCycleError):
                    query.add_equality(
                        ret_type, val_result.type, line=symbol.ast_node.line
                    )
                    continue

                raise val_result.error

            query.add_equality(ret_type, val_result.type, line=symbol.ast_node.line)

        return sig

    def VariableSymbol(self, query, symbol):
        if symbol.lookup is None or symbol.lookup.node_id is None:
            raise NidavellirInternalError(
                f"Variable symbol lookup is None: {symbol.lookup}"
            )

        if isinstance(symbol.lookup, FunctionSymbol):
            return QueryResult(type=query.function_signature(symbol.lookup))

        return query(
            QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=symbol.lookup.node_id)
        )

    def _query_type(self, query, node_id):
        result = query(QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=node_id))

        if not result.ok:
            raise result.error

        return result.type

    def _fresh_callee(self, query, symbol):
        line = symbol.ast_node.line

        return query.create_function_ref_var(
            name=f"func_ref_{symbol.node_id}",
            return_type=query.create_type_var(
                name=f"call_ret_{symbol.node_id}", line=line
            ),
            args_type=[
                query.create_type_var(
                    name=f"call_arg_{symbol.node_id}_{index}", line=line
                )
                for index in range(len(symbol.arguments))
            ],
            line=line,
        )

    def _callee_signature(self, query, symbol, target):
        callee = self._query_type(query, target.node_id)

        if isinstance(callee, TypeVar) and not isinstance(callee, FunctionRefTypeVar):
            fresh = self._fresh_callee(query, symbol)
            query.add_equality(callee, fresh, line=symbol.ast_node.line)
            callee = fresh

        if isinstance(callee, FunctionRefType):
            return callee.args_type, callee.return_type

        if isinstance(callee, BoundFunctionRefType):
            return callee.args_type, callee.return_type

        if isinstance(callee, ClassRefType):
            return callee.args_type, ClassType(ref=callee)

        if isinstance(callee, FunctionRefTypeVar):
            return callee.args_type, callee.return_type

        raise NidavellirTypeError(
            f"Cannot call non-callable type {callee}",
            line=symbol.ast_node.line,
        )

    def _check_call_arity(self, symbol, name, args_type):
        if len(symbol.arguments) != len(args_type):
            raise NidavellirTypeError(
                f"Function '{name}' expects {len(args_type)} "
                f"arguments, got {len(symbol.arguments)}",
                line=symbol.ast_node.line,
            )

    def _bind_call_arguments(self, query, symbol, args_type):
        for arg, param in zip(symbol.arguments, args_type):
            arg_type = self._query_type(query, arg.node_id)
            query.add_equality(arg_type, param, line=symbol.ast_node.line)

    def CallSymbol(self, query, symbol):
        target = symbol.target

        if not isinstance(target, (VariableSymbol, FieldAccessSymbol)):
            raise NidavellirNotImplementedError()

        name = target.name if isinstance(target, VariableSymbol) else target.access.name

        args_type, return_type = self._callee_signature(query, symbol, target)
        self._check_call_arity(symbol, name, args_type)
        self._bind_call_arguments(query, symbol, args_type)

        result_tv = query.create_type_var(
            name=f"call_{symbol.node_id}", line=symbol.ast_node.line
        )
        query.add_equality(
            return_type,
            result_tv,
            line=symbol.ast_node.line,
        )

        return result_tv

    def FieldAccessSymbol(self, query, symbol):
        target_type = self._query_type(query, symbol.target.node_id)
        result_tv = query.create_type_var(
            name=f"field_{symbol.node_id}", line=symbol.ast_node.line
        )
        query.add_member_access(
            target_type,
            symbol.access.name,
            result_tv,
            line=symbol.ast_node.line,
        )

        return result_tv

    def IntrinsicCallSymbol(self, query, symbol):
        assert isinstance(symbol.target, IntrinsicVarSymbol)
        intrinsic = symbol.target.Intrinsic
        assert intrinsic is not None
        try:
            intrinsic.type.params.check(symbol.arguments)
        except Exception as e:
            raise NidavellirTypeError(
                f"Intrinsic {intrinsic.name} called with invalid arguments",
                line=symbol.ast_node.line,
            )

        return intrinsic.type.return_type

    def WhileSymbol(self, query, symbol):
        cond = symbol.cond
        query(QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=cond.node_id))
        return None

    def _bound_sig(self, query, member, ref):
        sig = query.function_signature(member)

        # Argument 0 of a class function is always the receiver, whatever
        # it is named; bind the parameter to this class's instance type and
        # keep it in the bound signature's self slot. Work on a copy: the
        # cached signature is shared with direct calls.
        if member.args and sig.args_type:
            receiver = ClassType(ref=ref)
            query.add_equality(sig.args_type[0], receiver, line=member.ast_node.line)
            sig = BoundFunctionRefType(
                return_type=sig.return_type,
                args_type=list(sig.args_type[1:]),
                self_type=receiver,
                is_user_defined=sig.is_user_defined,
                function_id=sig.function_id,
            )

        return sig

    def ClassSymbol(self, query, symbol):
        ref = ClassRefType(class_id=symbol.node_id, debug_name=symbol.name.name)

        ref.fields = {
            name: self._query_type(query, member.node_id)
            for name, member in symbol.fields.items()
        }
        ref.methods = {
            name: self._bound_sig(query, member, ref)
            for name, member in symbol.methods.items()
        }
        ref.magics = {
            kind: self._bound_sig(query, member, ref)
            for kind, member in symbol.magics.items()
        }

        init = symbol.magics.get(MagicKind.INITIALIZER)

        if init is not None:
            ref.args_type = list(ref.magics[MagicKind.INITIALIZER].args_type)

        return ref

    def GlobalDeclareSymbol(self, q, s):
        return self.DeclareSymbol(q, s)

    def GlobalAssignSymbol(self, q, s):
        return self.AssignSymbol(q, s)

    def MergeAssignmentSymbol(self, q, s):
        return self.AssignSymbol(q, s.merge_sym)

    def resolve_expression(self, engine, symbol):
        sym_type = type(symbol)
        if sym_type in self.IGNORED:
            return QueryResult(type=None)

        name = sym_type.__name__
        fn = getattr(self, name, None)
        if fn is None:
            raise NidavellirInternalError(f"Resolver for {name} not found")

        res = fn(engine, symbol)
        if not isinstance(res, QueryResult):
            res = QueryResult(type=res)

        return res

    def resolve_raw(self, engine, key):
        symbol = engine.get_symbol(key.target_id)
        if symbol is None or key.target_id is None:
            raise NidavellirInternalError(f"Symbol {key} not found")

        return self.resolve_expression(engine, symbol)

    def register(self, engine):
        engine.register_processor(QueryKind.TYPE_OF_EXPRESSION, self.resolve_raw)
