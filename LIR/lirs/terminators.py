from dataclasses import dataclass

from .instructions import Instruction
from .values import Value


@dataclass(slots=True, repr=False, kw_only=True)
class Terminator(Instruction):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class Return(Terminator):
    value: Value | None = None
