from dataclasses import dataclass, field as dc_field
from typing import ClassVar

from utils.traversal import Child

from .base import NodeLIR
from .instructions import InstructionLIR
from .terminators import TerminatorLIR


@dataclass(slots=True, repr=False, kw_only=True)
class BasicBlockLIR(NodeLIR):
    __children__ = (
        "instructions",
        Child("terminator", optional=True),
    )

    id: int
    instructions: list[InstructionLIR] = dc_field(default_factory=list)
    terminator: TerminatorLIR | None = None

    @property
    def terminated(self) -> bool:
        return self.terminator is not None
