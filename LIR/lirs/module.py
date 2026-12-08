from dataclasses import dataclass, field as dc_field
from typing import ClassVar

from language.types import Type
from utils.traversal import Child

from .base import LIRNode
from .block import BasicBlock
from .values import Argument


@dataclass(slots=True, repr=False, kw_only=True)
class Function(LIRNode):
    __children__: ClassVar[tuple] = ("args", "blocks")

    name: str
    args: list[Argument] = dc_field(default_factory=list)
    blocks: list[BasicBlock] = dc_field(default_factory=list)
    # Alias of a ``blocks`` member, captured at function-scope entry;
    # rendered header-only via ``LIRNode._tree_ref_fields``.
    entry_block: BasicBlock | None = None
    type: Type | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class Module(LIRNode):
    __children__: ClassVar[tuple] = (
        "functions",
        Child("initializer", optional=True),
    )

    functions: list[Function] = dc_field(default_factory=list)
    initializer: Function | None = None
