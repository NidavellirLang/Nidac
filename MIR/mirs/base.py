from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from typing import ClassVar

from utils.tree_utils import TreeReprMixin
from utils.traversal import Child
from language.types import Type

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .stmts import FunctionMIR


@dataclass(slots=True, repr=False, kw_only=True)
class MIRNode(TreeReprMixin):
    __children__ = ()


@dataclass(slots=True, repr=False, kw_only=True)
class StmtMIR(MIRNode):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class ExprMIR(MIRNode):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class PreLoweringOnly(MIRNode):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class ModuleMIR(MIRNode):
    __children__ = (
        "functions",
        Child("initializer", optional=True),
    )

    functions: list[FunctionMIR] = dc_field(default_factory=list)
    initializer: FunctionMIR | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class ParamMIR(MIRNode):
    __children__ = (Child("default", optional=True),)

    id: int
    type: Type
    default: ExprMIR
