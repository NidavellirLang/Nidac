from dataclasses import dataclass
from typing import Any, TYPE_CHECKING

from utils.traversal import Child

from .base import ExprMIR, StmtMIR

if TYPE_CHECKING:
    from .blocks import BlockMIR


@dataclass(slots=True, repr=False, kw_only=True)
class TerminatorMIR(StmtMIR):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class ReturnTerminatorMIR(TerminatorMIR):
    __children__ = (Child("value", optional=True),)

    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class JumpMIR(TerminatorMIR):
    target: BlockMIR


@dataclass(slots=True, repr=False, kw_only=True)
class BranchMIR(TerminatorMIR):
    __children__ = ("condition",)

    condition: ExprMIR
    true: BlockMIR
    false: BlockMIR
