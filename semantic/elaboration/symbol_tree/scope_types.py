from enum import Enum, auto

from AST.base import ClassAST, FunctionAST, IfAST


class ScopeType(Enum):
    GLOBAL = auto()
    FUNCTION = auto()
    CLASS = auto()
    BLOCK = auto()
    IF = auto()


def scope_type_of(node):
    """The scope type a traversal node opens when it is a scope boundary."""

    if isinstance(node, FunctionAST):
        return ScopeType.FUNCTION

    if isinstance(node, ClassAST):
        return ScopeType.CLASS

    if isinstance(node, IfAST):
        return ScopeType.IF

    return ScopeType.BLOCK
