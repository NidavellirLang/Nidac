from dataclasses import dataclass, field as dc_field
from .base import LIROperation, LIR
from .values import Value
from language.types import Type


@dataclass(slots=True)
class LIRSequence(LIR):
    instructions: list[Instruction] = dc_field(default_factory=list)

    def append(self, instruction: Instruction):
        self.instructions.append(instruction)

    def extend(self, instructions):
        self.instructions.extend(instructions)


@dataclass(slots=True, repr=False, kw_only=True)
class Instruction(LIROperation):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class Load(Instruction):
    pointer: Value
    type: Type
    id: int


@dataclass(slots=True, repr=False, kw_only=True)
class Alloca(Instruction):
    id: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class Store(Instruction):
    pointer: Value
    value: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Call(Instruction):
    function: Value
    args: list[Value] = dc_field(default_factory=list)
    type: Type
