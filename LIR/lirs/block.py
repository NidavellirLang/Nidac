from dataclasses import dataclass, field as dc_field
from typing import ClassVar

from utils.traversal import Child

from .base import LIRNode
from .instructions import Instruction
from .terminators import Terminator


@dataclass(slots=True, repr=False, kw_only=True)
class BasicBlock(LIRNode):
    __children__: ClassVar[tuple] = (
        "instructions",
        Child("terminator", optional=True),
    )

    id: int
    instructions: list[Instruction] = dc_field(default_factory=list)
    terminator: Terminator | None = None

    @property
    def terminated(self) -> bool:
        return self.terminator is not None
