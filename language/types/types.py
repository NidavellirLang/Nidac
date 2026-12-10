from dataclasses import dataclass, field as dc_field
from typing import Any

from utils.tree_utils import TreeReprMixin, _paint, _CYAN, _MAGENTA


@dataclass(repr=False, slots=True, kw_only=True)
class Type(TreeReprMixin):
    ptr: int = dc_field(default=0)
    is_user_defined: bool = False

    def __repr__(self):
        return _USER_NAMES.get(type(self), type(self).__name__)


@dataclass(repr=False, slots=True, kw_only=True)
class Numeric(Type):  # Helper
    pass


@dataclass(repr=False, slots=True, kw_only=True)
class IntType(Numeric):
    bits: int = -1
    signed: bool = False


@dataclass(repr=False, slots=True, kw_only=True)
class FloatType(Numeric):
    bits: int = dc_field(default=-1)
    signed: bool = dc_field(default=False)


@dataclass(repr=False, slots=True, kw_only=True)
class BooleanType(Type):
    pass


@dataclass(repr=False, slots=True, kw_only=True)
class CallableType(Type):
    pass


@dataclass(repr=False, slots=True, kw_only=True)
class FunctionRefType(CallableType):
    return_type: Type
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class ClassRefType(CallableType):
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class IntrinsicCallableType(CallableType):
    params: Any
    return_type: Any


@dataclass(repr=False, slots=True, kw_only=True)
class StringType(Type):
    pass


@dataclass(repr=False, slots=True, kw_only=True)
class NoneType(Type):
    pass


@dataclass(repr=False, slots=True, kw_only=True)
class ClassType(Type):
    pass


_USER_NAMES = {
    IntType: "int",
    FloatType: "float",
    BooleanType: "bool",
    StringType: "str",
    NoneType: "none",
    Numeric: "number",
    CallableType: "callable",
    FunctionRefType: "function",
    IntrinsicCallableType: "intrinsic",
    ClassType: "class",
    Type: "type",
}
