from dataclasses import dataclass, field as dc_field
from typing import ClassVar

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
class HeapAlloc(Instruction):
    alloc_type: Type
    zeroed: bool = True


@dataclass(slots=True, repr=False, kw_only=True)
class HeapFree(Instruction):
    __children__: ClassVar[tuple] = ("pointer",)

    pointer: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Load(Instruction):
    __children__: ClassVar[tuple] = ("pointer",)

    pointer: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Store(Instruction):
    __children__: ClassVar[tuple] = ("pointer", "value")

    pointer: Value
    value: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Call(Instruction):
    __children__: ClassVar[tuple] = ("function", "args")

    function: Value
    args: list[Value] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class IntrinsicCall(Instruction):
    __children__: ClassVar[tuple] = ("args",)

    intrinsic: IntrinsicDefinition
    args: list[Value] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class Unary(Instruction):
    __children__: ClassVar[tuple] = ("operand",)

    op: UnaryOp
    operand: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Binary(Instruction):
    __children__: ClassVar[tuple] = ("left", "right")

    left: Value
    op: BinaryOp
    right: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Compare(Instruction):
    __children__: ClassVar[tuple] = ("left", "right")

    left: Value
    op: BinaryOp
    right: Value
