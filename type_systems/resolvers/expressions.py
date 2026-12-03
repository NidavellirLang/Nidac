from utils.errors import *
from ..query import QueryResult, QueryKind, QueryKey, TypeVar
from language.types import IntType, FloatType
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

    def AssignSymbol(self, query, symbol):
        declared = symbol.declared
        assert declared is not None
        return query(
            QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=declared.node_id)
        )

    def resolve_expression(self, engine, symbol):
        sym_type = type(symbol)
        if sym_type in self.IGNORED:
            return QueryResult(type=None)

        name = sym_type.__name__
        fn = getattr(self, name)
        return fn(engine, symbol)

    def resolve_raw(self, engine, key):
        symbol = engine.get_symbol(key.target_id)
        if symbol is None:
            raise NidavellirInternalError(f"Symbol {key} not found")

        return self.resolve_expression(engine, symbol)

    def register(self, engine):
        engine.register_processor(QueryKind.TYPE_OF_EXPRESSION, self.resolve_raw)


RESOLVERS.append(ExpressionResolver)
