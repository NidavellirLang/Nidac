from dataclasses import dataclass
from typing import Any, ClassVar

from utils.traversal import Child

from .instructions import Instruction
from .values import Value


@dataclass(slots=True, repr=False, kw_only=True)
class Terminator(Instruction):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class Return(Terminator):
    __children__: ClassVar[tuple] = (Child("value", optional=True),)

    value: Value


@dataclass(slots=True, repr=False, kw_only=True)
class Jump(Terminator):
    # ``target`` aliases a ``Function.blocks`` member; not a child.
    target: Any  # "BasicBlock"


@dataclass(slots=True, repr=False, kw_only=True)
class Branch(Terminator):
    __children__: ClassVar[tuple] = ("condition",)

    condition: Value
    # ``true``/``false`` alias ``Function.blocks`` members; not children.
    true: Any  # "BasicBlock"
    false: Any
