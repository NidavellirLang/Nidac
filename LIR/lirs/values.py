from dataclasses import dataclass

from language.types import Type

from .base import NodeLIR


@dataclass(slots=True, repr=False, kw_only=True)
class ValueLIR(NodeLIR):
    id: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class ArgumentLIR(ValueLIR):
    name: str
    index: int = -1


@dataclass(slots=True, repr=False, kw_only=True)
class ConstantLIR(ValueLIR):
    value: int | float | bool | str | None


@dataclass(slots=True, repr=False, kw_only=True)
class FunctionRefLIR(ValueLIR):
    func_id: int
