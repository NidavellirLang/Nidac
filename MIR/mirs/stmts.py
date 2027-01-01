from __future__ import annotations

from dataclasses import dataclass, field as dc_field

from language.types import Type
from language.magics import MagicKind
from .base import MIRNode, ParamMIR, StmtMIR, ExprMIR, PreLoweringOnly
from .blocks import BlockMIR
from .exprs import FieldAccessMIR
from ..storage import MemoryPreference


@dataclass(slots=True, repr=False, kw_only=True)
class FunctionMIR(StmtMIR):
    __scope__ = True
    __children__ = ("args", "body")

    id: int
    args: list[ParamMIR] = dc_field(default_factory=list)
    body: list[StmtMIR] = dc_field(default_factory=list)

    type: Type
    is_main: bool = False


@dataclass(slots=True, kw_only=True, repr=False)
class FunctionCFGMIR(StmtMIR):
    __scope__ = True
    __children__ = ("args", "blocks")

    # Alias of a ``blocks`` member, captured at function-scope entry;
    # rendered header-only.
    _tree_ref_fields = ("entry_block",)

    id: int
    args: list[ParamMIR] = dc_field(default_factory=list)
    blocks: list[BlockMIR] = dc_field(default_factory=list)
    entry_block: BlockMIR | None = None

    type: Type
    is_main: bool = False


@dataclass(slots=True, repr=False, kw_only=True)
class ClassMIR(StmtMIR, PreLoweringOnly):
    __scope__ = True
    __children__ = ("methods", "magics", "fields")

    id: int
    type: Type

    fields: list[DeclareMIR | DeclareOnlyMIR] = dc_field(default_factory=list)
    methods: list[FunctionMIR] = dc_field(default_factory=list)
    magics: dict[MagicKind, FunctionMIR] = dc_field(default_factory=dict)


@dataclass(slots=True, repr=False, kw_only=True)
class DataslotMIR(StmtMIR):
    __children__ = ("declarations",)

    id: int
    type: Type

    declarations: list[DeclareOnlyMIR] = dc_field(default_factory=list)
    initializer: int | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class ReturnMIR(StmtMIR):
    __children__ = ("value",)

    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class DeclareMIR(StmtMIR):
    __children__ = ("value",)

    target: int
    value: ExprMIR
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class DeclareOnlyMIR(StmtMIR):
    target: int
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class GlobalDeclareMIR(StmtMIR):
    __children__ = ("value",)

    target: int
    value: ExprMIR
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class AssignMIR(StmtMIR):
    __children__ = ("value",)

    target: int
    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class StoreMIR(StmtMIR):
    __children__ = ("value",)

    target: int
    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class FieldAssignMIR(StmtMIR):
    __children__ = ("target", "value")

    target: FieldAccessMIR
    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class GlobalAssignMIR(StmtMIR):
    __children__ = ("value",)

    target: int
    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class StmtExprMIR(StmtMIR):
    __children__ = ("expr",)

    expr: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class AllocMIR(StmtMIR):
    target: int
    kind: MemoryPreference
    zeroed: bool = True
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class FreeMIR(StmtMIR):
    address: ExprMIR
    kind: MemoryPreference


@dataclass(slots=True, repr=False, kw_only=True)
class IfMIR(StmtMIR):
    __scope__ = True
    __children__ = ("condition", "then", "false")

    condition: ExprMIR
    then: list[StmtMIR] = dc_field(default_factory=list)
    false: list[StmtMIR] = dc_field(default_factory=list)
