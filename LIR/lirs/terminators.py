from dataclasses import dataclass

from .instructions import Instruction
from .values import Value
from typing import Any


@dataclass(slots=True, repr=False, kw_only=True)
class Terminator(Instruction):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class Return(Terminator):
    value: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Jump(Terminator):
    target: Any  # "BasicBlock"


@dataclass(slots=True, repr=False, kw_only=True)
class Branch(Terminator):
    condition: Value
    true: Any  # "BasicBlock"
    false: Any
