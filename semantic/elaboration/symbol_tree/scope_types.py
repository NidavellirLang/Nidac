from enum import Enum, auto

from AST.base import ClassAST, FunctionAST


class ScopeType(Enum):
    GLOBAL = auto()
    FUNCTION = auto()
    CLASS = auto()
    BLOCK = auto()


def scope_type_of(node):
    """The scope type a traversal node opens when it is a scope boundary."""

    if isinstance(node, FunctionAST):
        return ScopeType.FUNCTION

    if isinstance(node, ClassAST):
        return ScopeType.CLASS

    return ScopeType.BLOCK
