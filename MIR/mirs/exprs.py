from dataclasses import dataclass, field as dc_field
from language.binaryops import BinaryOp
from language.types import Type
from language.intrinsics.keys import IntrinsicDefinition
from .base import MIRNode, ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class CallMIR(ExprMIR):
    callee: ExprMIR
    args: list[ExprMIR] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class IntrinsicCallMIR(ExprMIR):
    intrinsic: IntrinsicDefinition
    args: list[ExprMIR] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class BinaryOpMIR(ExprMIR):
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
