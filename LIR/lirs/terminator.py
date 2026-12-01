from dataclasses import dataclass

from .base import LIROperation
from .values import Value


@dataclass(slots=True, repr=False, kw_only=True)
class Terminator(LIROperation):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class Return(Terminator):
    value: Value | None = None
