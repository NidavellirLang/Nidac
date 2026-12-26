from dataclasses import dataclass, field as dc_field
from typing import ClassVar

from language.binaryops import BinaryOp
from language.types import Type
from language.intrinsics.keys import IntrinsicDefinition
from .base import MIRNode, ExprMIR, PreLoweringOnly, StmtMIR
from ..storage import MemoryPreference


@dataclass(slots=True, repr=False, kw_only=True)
class CallMIR(ExprMIR):
    __children__ = ("callee", "args")

    callee: ExprMIR
    args: list[ExprMIR] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class BoundCallMIR(ExprMIR):
    __children__ = ("callee", "args")

    callee: ExprMIR
    args: list[ExprMIR] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class IntrinsicCallMIR(ExprMIR):
    __children__ = ("args",)

    intrinsic: IntrinsicDefinition
    args: list[ExprMIR] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class BinaryOpMIR(ExprMIR):
    __children__ = ("left", "right")

    left: ExprMIR
    op: BinaryOp
    right: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class VariableMIR(ExprMIR):
    target: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class ConstantMIR(ExprMIR):
    value: int | float | str | bool | None
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class FieldAccessMIR(MIRNode):
    __children__ = ("target",)

    target: ExprMIR
    access: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class BoundMethodMIR(ExprMIR):
    target: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class BoundBoxMIR(StmtMIR):
    id: int


@dataclass(slots=True, repr=False, kw_only=True)
class BoundCallMIR(ExprMIR):
    __children__ = ("callee", "args")

    callee: BoundBoxMIR
    args: list[ExprMIR] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class DataslotCreateMIR(ExprMIR):
    target: int
    type: Type

    mem_strategy: MemoryPreference | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class BoundBoxCreate(ExprMIR):
    receiver: int
    method: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class BoundBoxGetReceiver(ExprMIR):
    bound_box: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class BoundBoxGetMethod(ExprMIR):
    bound_box: int
    type: Type
