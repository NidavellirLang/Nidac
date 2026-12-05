from dataclasses import dataclass, field as dc_field
from utils.tree_utils import TreeReprMixin
from language.types import Type


@dataclass(slots=True, repr=False, kw_only=True)
class LIR(TreeReprMixin):
    __children__ = ()


@dataclass(slots=True, repr=False, kw_only=True)
class LIROperation(LIR):
    __children__ = ()


@dataclass(slots=True, repr=False, kw_only=True)
class Function(LIR):
    name: str
    args: list
    blocks: list
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class FunctionArg(LIR):
    name: str
    type: Type
    id: int


@dataclass(repr=False, slots=True, kw_only=True)
class Module(LIR):
    # TODO: impl import and globals
    # imports: list[LIR]
    # globals: list[LIR]
    functions: list[Function] = dc_field(default_factory=list)
    initializer: Function = dc_field(default=None)
