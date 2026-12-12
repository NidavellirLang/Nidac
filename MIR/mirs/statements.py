from dataclasses import dataclass
from typing import ClassVar

from .base import MIRNode
from .values import Value


@dataclass(slots=True, repr=False, kw_only=True)
class Return(MIRNode):
    __children__ = ("value",)

    value: Value
