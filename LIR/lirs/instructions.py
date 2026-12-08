from dataclasses import dataclass, field as dc_field

from language.binaryops import BinaryOp, UnaryOp
from language.intrinsics.keys import IntrinsicDefinition
from language.types import Type

from .values import Value


@dataclass(slots=True, repr=False, kw_only=True)
class Instruction(Value):
    id: int | None = None
    type: Type | None = None

    @property
    def produces_value(self) -> bool:
        return self.id is not None


@dataclass(slots=True, repr=False, kw_only=True)
class Alloca(Instruction):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class Load(Instruction):
    pointer: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Store(Instruction):
    pointer: Value
    value: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Call(Instruction):
    function: Value
    args: list[Value] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class IntrinsicCall(Instruction):
    intrinsic: IntrinsicDefinition
    args: list[Value] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class Unary(Instruction):
    op: UnaryOp
    operand: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Binary(Instruction):
    left: Value
    op: BinaryOp
    right: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Compare(Instruction):
    left: Value
    op: BinaryOp
    right: Value
