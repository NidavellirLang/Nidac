from dataclasses import dataclass, field as dc_field
from typing import ClassVar

from language.binaryops import BinaryOp, UnaryOp
from language.intrinsics.keys import IntrinsicDefinition
from language.types import Type

from .values import ValueLIR


@dataclass(slots=True, repr=False, kw_only=True)
class InstructionLIR(ValueLIR):
    id: int | None = None
    type: Type | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class AllocaLIR(InstructionLIR):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class HeapAllocLIR(InstructionLIR):
    alloc_type: Type
    zeroed: bool = True


@dataclass(slots=True, repr=False, kw_only=True)
class LoadLIR(InstructionLIR):
    __children__ = ("pointer",)

    pointer: ValueLIR


@dataclass(slots=True, repr=False, kw_only=True)
class StoreLIR(InstructionLIR):
    __children__ = ("pointer", "value")

    pointer: ValueLIR
    value: ValueLIR


@dataclass(slots=True, repr=False, kw_only=True)
class CallLIR(InstructionLIR):
    __children__ = ("function", "args")

    function: ValueLIR
    args: list[ValueLIR] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class IntrinsicCallLIR(InstructionLIR):
    __children__ = ("args",)

    intrinsic: IntrinsicDefinition
    args: list[ValueLIR] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class UnaryLIR(InstructionLIR):
    __children__ = ("operand",)

    op: UnaryOp
    operand: ValueLIR


@dataclass(slots=True, repr=False, kw_only=True)
class BinaryLIR(InstructionLIR):
    __children__ = ("left", "right")

    left: ValueLIR
    op: BinaryOp
    right: ValueLIR


@dataclass(slots=True, repr=False, kw_only=True)
class CompareLIR(InstructionLIR):
    __children__ = ("left", "right")

    left: ValueLIR
    op: BinaryOp
    right: ValueLIR
