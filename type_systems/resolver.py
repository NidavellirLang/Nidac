from utils.errors import *
from .inference import QueryResult
from language.types import IntType, FloatType
from semantic.symbol_types import *


def resolve_expression_type(engine, key):
    symbol = engine.get_symbol(key.target_id)

    if isinstance(symbol, NumberSymbol):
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
