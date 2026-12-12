from dataclasses import dataclass

from language.types import Type

from .base import MIRNode


@dataclass(slots=True, repr=False, kw_only=True)
class Value(MIRNode):
    id: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class Argument(Value):
    name: str
    index: int = -1


@dataclass(slots=True, repr=False, kw_only=True)
class Constant(Value):
    value: int | float | bool | str | None


@dataclass(slots=True, repr=False, kw_only=True)
class FunctionRef(Value):
    func_id: int
