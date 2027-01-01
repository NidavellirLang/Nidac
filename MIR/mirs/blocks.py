from dataclasses import dataclass, field as dc_field

from utils.traversal import Child

from .base import MIRNode, StmtMIR
from .terminators import TerminatorMIR


@dataclass(slots=True, repr=False, kw_only=True)
class BlockMIR(MIRNode):
    __children__ = (
        "stmts",
        Child("terminator", optional=True),
    )

    id: int
    stmts: list[StmtMIR] = dc_field(default_factory=list)
    terminator: TerminatorMIR | None = None

    @property
    def terminated(self) -> bool:
        return self.terminator is not None
