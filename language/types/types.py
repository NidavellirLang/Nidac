from dataclasses import dataclass, field as dc_field
from typing import Any

from language.magics import MagicKind

from utils.tree_utils import TreeReprMixin
from utils.traversal import Child

from utils import SysArgs


@dataclass(repr=False, slots=True, kw_only=True)
class Type(TreeReprMixin):
    __children__ = ()

    ptr: int = dc_field(default=0)
    is_user_defined: bool = False

    if not SysArgs.verbose_logs:

        def __repr__(self):
            return _USER_NAMES.get(type(self), type(self).__name__)


@dataclass(repr=False, slots=True, kw_only=True)
class Numeric(Type):
    __children__ = ()


@dataclass(repr=False, slots=True, kw_only=True)
class IntType(Numeric):
    __children__ = ()

    bits: int = -1
    signed: bool = False


@dataclass(repr=False, slots=True, kw_only=True)
class FloatType(Numeric):
    __children__ = ()

    bits: int = dc_field(default=-1)
    signed: bool = dc_field(default=False)


@dataclass(repr=False, slots=True, kw_only=True)
class BooleanType(Type):
    __children__ = ()


@dataclass(repr=False, slots=True, kw_only=True)
class CallableType(Type):
    __children__ = ()


@dataclass(repr=False, slots=True, kw_only=True)
class FunctionRefType(CallableType):
    __children__ = ("args_type", "return_type")

    return_type: Type
    function_id: int
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class BoundFunctionRefType(CallableType):
    __children__ = ("args_type", "return_type", Child("self_type", optional=True))

    self_type: Type | None = None

    return_type: Type
    function_id: int
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class BoundBoxType(Type):
    __children__ = ()


@dataclass(repr=False, slots=True, kw_only=True)
class FieldEnabledType(Type):
    __children__ = ("fields", "methods", "magics")

    fields: dict[str | int, Type] = dc_field(default_factory=dict)
    methods: dict[str | int, FunctionRefType] = dc_field(default_factory=dict)
    magics: dict[MagicKind, FunctionRefType] = dc_field(default_factory=dict)

    def field_id(self, name):
        return {field: index for index, field in enumerate(self.fields)}[name]


@dataclass(repr=False, slots=True, kw_only=True)
class DataslotRefType(CallableType):
    __children__ = ("args_type",)

    dataslot_id: int
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class DataslotType(FieldEnabledType):
    __children__ = ("fields", "methods", "magics", "ref")

    ref: DataslotRefType


@dataclass(repr=False, slots=True, kw_only=True)
class ClassRefType(CallableType):
    __children__ = ("args_type",)

    """The class definition itself: constructor signature plus the
    member tables (fields/methods/magics) its instances expose.
    """

    _tree_skip_fields = ("fields", "methods", "magics")

    class_id: int
    debug_name: str = ""
    args_type: list[Type] = dc_field(default_factory=list)


@dataclass(repr=False, slots=True, kw_only=True)
class ClassType(FieldEnabledType):
    __children__ = ("fields", "methods", "magics", "ref")

    """Type of an instantiated class object."""

    ref: ClassRefType


@dataclass(repr=False, slots=True, kw_only=True)
class IntrinsicCallableType(CallableType):
    # ``params`` is a ``ParamsType``, not a traversable type node, so only
    # ``return_type`` can be a child.
    __children__ = (Child("return_type", optional=True),)

    params: Any
    return_type: Any


@dataclass(repr=False, slots=True, kw_only=True)
class StringType(Type):
    __children__ = ()


@dataclass(repr=False, slots=True, kw_only=True)
class NoneType(Type):
    __children__ = ()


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
