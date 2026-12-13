from dataclasses import dataclass, field as dc_field
from typing import ClassVar

from language.types import Type
from utils.traversal import Child

from .base import NodeLIR
from .block import BasicBlockLIR
from .values import ArgumentLIR


@dataclass(slots=True, repr=False, kw_only=True)
class FunctionLIR(NodeLIR):
    __children__ = ("args", "blocks")

    id: int
    args: list[ArgumentLIR] = dc_field(default_factory=list)
    blocks: list[BasicBlockLIR] = dc_field(default_factory=list)
    # Alias of a ``blocks`` member, captured at function-scope entry;
    # rendered header-only via ``NodeLIR._tree_ref_fields``.
    entry_block: BasicBlockLIR | None = None
    type: Type | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class ModuleLIR(NodeLIR):
    __children__ = (
        "functions",
        Child("initializer", optional=True),
    )

    functions: list[FunctionLIR] = dc_field(default_factory=list)
    initializer: FunctionLIR | None = None
