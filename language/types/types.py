from dataclasses import dataclass, field as dc_field
from typing import Any

from language.magics import MagicKind

from utils.tree_utils import TreeReprMixin, _paint, _CYAN, _MAGENTA

from utils import SysArgs


@dataclass(repr=False, slots=True, kw_only=True)
class Type(TreeReprMixin):
    ptr: int = dc_field(default=0)
    is_user_defined: bool = False

    if not SysArgs.verbose_logs:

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
    function_id: int
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class BoundFunctionRefType(FunctionRefType):
    """A method bound to a receiver: self already supplied, so args_type
    excludes it and self_type records the receiver's instance type."""

    self_type: Type | None = None


@dataclass(repr=False, slots=True, kw_only=True)
class BoundBoxType(Type):
    pass


@dataclass(repr=False, slots=True, kw_only=True)
class FieldEnabledType(Type):
    """A type whose instances carry named members (fields/methods/magics).

    Any future type allowing field access can reuse this member table.
    """

    fields: dict[str, Type] = dc_field(default_factory=dict)
    methods: dict[str, FunctionRefType] = dc_field(default_factory=dict)
    magics: dict[MagicKind, FunctionRefType] = dc_field(default_factory=dict)

    def field_id(self, name):
        return {field: index for index, field in enumerate(self.fields)}[name]


@dataclass(repr=False, slots=True, kw_only=True)
class DataslotRefType(CallableType):
    dataslot_id: int
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class DataslotType(FieldEnabledType):
    ref: DataslotRefType


@dataclass(repr=False, slots=True, kw_only=True)
class ClassRefType(CallableType):
    """The class definition itself: constructor signature plus the
    member tables (fields/methods/magics) its instances expose.
    """

    _tree_skip_fields = ("fields", "methods", "magics")

    class_id: int
    debug_name: str = ""
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class ClassType(FieldEnabledType, Type):
    """Type of an instantiated class object."""

    ref: ClassRefType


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


_USER_NAMES = {
    IntType: "Int",
    FloatType: "Float",
    BooleanType: "bool",
    StringType: "str",
    NoneType: "None",
    Numeric: "Number",
    CallableType: "callable",
    FunctionRefType: "Function",
    BoundFunctionRefType: "bound method",
    IntrinsicCallableType: "intrinsic",
    FieldEnabledType: "field-enabled",
    ClassRefType: "class",
    ClassType: "instanced-class",
    Type: "type",
}
