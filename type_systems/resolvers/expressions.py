from utils.errors import *
from ..query import QueryResult, QueryKind, QueryKey, TypeVar, QueryCycleError
from language.types import *
from language.binaryops import BinaryOp
from semantic.symbol_types import *
from .resolver import RESOLVERS


class ExpressionResolver:
    IGNORED = (IdentifierSymbol,)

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
        declared = symbol.type
        if declared is not None:
            if isinstance(declared, TypeVar):
                return declared
            if isinstance(declared, Type):
                return declared

        value = getattr(symbol, "value", None)
        if value is not None and getattr(value, "node_id", None) is not None:
            result = query(
                QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=value.node_id)
            )
            if not result.ok:
                raise result.error

            return QueryResult(type=result.type)

        if declared is None:
            symbol.type = query.create_type_var(name=f"decl_{symbol.node_id}")

        return symbol.type

    def AssignSymbol(self, query, symbol):
        declared = symbol.declared
        assert declared is not None

        declared_result = query(
            QueryKey(
                kind=QueryKind.TYPE_OF_EXPRESSION,
                target_id=declared.node_id,
            )
        )

        if not declared_result.ok:
            raise declared_result.error

        if symbol.value is not None:
            value_result = query(
                QueryKey(
                    kind=QueryKind.TYPE_OF_EXPRESSION,
                    target_id=symbol.value.node_id,
                )
            )

            if not value_result.ok:
                raise value_result.error

            query.add_equality(
                declared_result.type,
                value_result.type,
                line=symbol.ast_node.line,
            )

        if symbol.type is None:
            symbol.type = query.create_type_var(name=f"assign_{symbol.node_id}")

        query.add_equality(
            declared_result.type,
            symbol.type,
            line=symbol.ast_node.line,
        )

        return declared_result

    _ARITH_OPS = (BinaryOp.ADD, BinaryOp.SUB, BinaryOp.MUL, BinaryOp.DIV, BinaryOp.MOD)
    _LOGIC_OPS = (BinaryOp.AND, BinaryOp.OR)

    def BinaryOpSymbol(self, query, symbol):
        if symbol.type is None:
            symbol.type = query.create_type_var(name=f"binop_{symbol.node_id}")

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
            result_tv = query.create_type_var(name=f"arith_{symbol.node_id}")
            query.add_operator(op, left_type, right_type, result_tv)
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
        if symbol.type is None:
            symbol.type = query.create_type_var(name=f"fn_{symbol.node_id}")

        ret_type = symbol.type

        arg_types = []

        for arg in symbol.args:
            arg_typ = arg.type
            if arg_typ is None:
                arg_typ = query.create_type_var(name=f"fn_arg_{arg.node_id}")

            arg_types.append(arg_typ)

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

        if isinstance(ret_type, Type) and not ret_type.is_user_defined:
            if not symbol.returned:
                ret_type = NoneType()

        return FunctionRefType(
            return_type=ret_type,
            args_type=arg_types,
            is_user_defined=True,
        )

    def VariableSymbol(self, query, symbol):
        if symbol.lookup is None or symbol.lookup.node_id is None:
            raise NidavellirInternalError(
                f"Variable symbol lookup is None: {symbol.lookup}"
            )

        return query(
            QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=symbol.lookup.node_id)
        )

    def CallSymbol(self, query, symbol):
        target = symbol.target
        if isinstance(target, VariableSymbol):
            target = query(
                QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=target.node_id)
            )
        else:
            raise NidavellirNotImplementedError()

        if target is None:
            raise NidavellirInternalError("Target is None")

        if not isinstance(target.type, CallableType):
            raise NidavellirTypeError(
                f"Cannot call non-callable type {target.type} at {symbol.ast_node.line}"
            )

        fn_signature_qr = query(
            QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=symbol.lookup.node_id)
        )

        if not fn_signature_qr.ok:
            raise NidavellirInternalError("fn_signature_qr is None")

        args_type = fn_signature_qr.type.args_type
        assert len(args_type) == len(symbol.arguments)

        for arg, param in zip(symbol.arguments, args_type):
            query.add_equality(
                query(
                    QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=arg.node_id)
                ).type,
                param,
                line=symbol.ast_node.line,
            )

        result_tv = query.create_type_var(name=f"call_{symbol.node_id}")
        query.add_equality(
            target.type.return_type,
            result_tv,
            line=symbol.ast_node.line,
        )

        return result_tv

    def IntrinsicVarSymbol(self, query, symbol):
        pass

    def IntrinsicCallSymbol(self, query, symbol):
        assert isinstance(symbol.target, IntrinsicVarSymbol)
        intrinsic = symbol.target.Intrinsic
        assert intrinsic is not None
        try:
            intrinsic.type.params.check(symbol.arguments)
        except Exception as e:
            raise NidavellirTypeError(
                f"Intrinsic {intrinsic.name} called with invalid arguments at {symbol.ast_node.line}"
            )

        return intrinsic.type.return_type

    def WhileSymbol(self, query, symbol):
        cond = symbol.cond
        query(QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=cond.node_id))
        return None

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


RESOLVERS.append(ExpressionResolver)
