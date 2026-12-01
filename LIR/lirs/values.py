from language.types import *
from .base import LIR


@dataclass(slots=True, repr=False, kw_only=True)
class Value(LIR):
    id: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class Argument(Value):
    index: int


@dataclass(slots=True, repr=False, kw_only=True)
class Constant(Value):
    value: int | float | bool | str
