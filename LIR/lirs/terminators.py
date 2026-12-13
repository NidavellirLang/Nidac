from dataclasses import dataclass
from typing import Any, ClassVar

from utils.traversal import Child

from .instructions import InstructionLIR
from .values import ValueLIR


@dataclass(slots=True, repr=False, kw_only=True)
class TerminatorLIR(InstructionLIR):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class ReturnLIR(TerminatorLIR):
    __children__ = (Child("value", optional=True),)

    value: ValueLIR


@dataclass(slots=True, repr=False, kw_only=True)
class JumpLIR(TerminatorLIR):
    # ``target`` aliases a ``FunctionLIR.blocks`` member; not a child.
    target: Any  # "BasicBlockLIR"


@dataclass(slots=True, repr=False, kw_only=True)
class BranchLIR(TerminatorLIR):
    __children__ = ("condition",)

    condition: ValueLIR
    # ``true``/``false`` alias ``FunctionLIR.blocks`` members; not children.
    true: Any  # "BasicBlockLIR"
    false: Any
