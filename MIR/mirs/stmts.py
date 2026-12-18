from dataclasses import dataclass, field as dc_field
from typing import ClassVar

from language.types import Type
from .base import MIRNode, ParamMIR, StmtMIR, ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class FunctionMIR(StmtMIR):
    __scope__ = True
    __children__ = ("args", "body")

    id: int
    args: list[ParamMIR] = dc_field(default_factory=list)
    body: list[StmtMIR] = dc_field(default_factory=list)

    type: Type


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
class GlobalAssignMIR(StmtMIR):
    __children__ = ("value",)

    target: int
    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class StmtExprMIR(StmtMIR):
    __children__ = ("expr",)

    expr: ExprMIR
