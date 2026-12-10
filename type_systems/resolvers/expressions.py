from utils.errors import *
from ..query import QueryResult, QueryKind, QueryKey, TypeVar, QueryCycleError
from language.types import *
from language.binaryops import BinaryOp
from semantic.symbol_types import *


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
        annotated = symbol.type is not None

        if symbol.type is None:
            symbol.type = query.create_type_var(
                name=f"decl_{symbol.node_id}", line=symbol.ast_node.line
            )

        declared = symbol.type

        value = getattr(symbol, "value", None)
        if value is not None and getattr(value, "node_id", None) is not None:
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

        # Prefer the declared symbol's own type (TypeVar for inferred decls):
        # it carries the declaration line, unlike the value type DeclareSymbol
        # returns.
        declared_type = (
            declared.type if declared.type is not None else declared_result.type
        )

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
                declared_type,
                value_result.type,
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

        return declared_result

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

    def _callee_type(self, query, symbol, target):
        result = query(
            QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=target.node_id)
        )

        if not result.ok:
            raise result.error

        callee = result.type

        if isinstance(callee, TypeVar):
            # Unknown yet (e.g. an unannotated parameter): bind it to a
            # fresh function type shaped by this call site and let the
            # solver check it against the binding constraints.
            callee = FunctionRefType(
                return_type=query.create_type_var(
                    name=f"call_ret_{symbol.node_id}", line=symbol.ast_node.line
                ),
                args_type=[
                    query.create_type_var(
                        name=f"call_arg_{symbol.node_id}_{index}",
                        line=symbol.ast_node.line,
                    )
                    for index in range(len(symbol.arguments))
                ],
            )
            query.add_equality(result.type, callee, line=symbol.ast_node.line)

        if not isinstance(callee, FunctionRefType):
            raise NidavellirTypeError(
                f"Cannot call non-callable type {callee}",
                line=symbol.ast_node.line,
            )

        return callee

    def _check_call_arity(self, symbol, target, callee):
        if len(symbol.arguments) != len(callee.args_type):
            raise NidavellirTypeError(
                f"Function '{target.name}' expects {len(callee.args_type)} "
                f"arguments, got {len(symbol.arguments)}",
                line=symbol.ast_node.line,
            )

    def _bind_call_arguments(self, query, symbol, callee):
        for arg, param in zip(symbol.arguments, callee.args_type):
            arg_result = query(
                QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=arg.node_id)
            )

            if not arg_result.ok:
                raise arg_result.error

            query.add_equality(arg_result.type, param, line=symbol.ast_node.line)

    def CallSymbol(self, query, symbol):
        target = symbol.target

        if not isinstance(target, VariableSymbol):
            raise NidavellirNotImplementedError()

        callee = self._callee_type(query, symbol, target)
        self._check_call_arity(symbol, target, callee)
        self._bind_call_arguments(query, symbol, callee)

        result_tv = query.create_type_var(
            name=f"call_{symbol.node_id}", line=symbol.ast_node.line
        )
        query.add_equality(
            callee.return_type,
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
                f"Intrinsic {intrinsic.name} called with invalid arguments",
                line=symbol.ast_node.line,
            )

        return intrinsic.type.return_type

    def WhileSymbol(self, query, symbol):
        cond = symbol.cond
        query(QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=cond.node_id))
        return None

    def ClassSymbol(self, query, symbol):
        raise Exception(symbol)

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
