from dataclasses import dataclass, field as dc_field
from language.types import Type
from .base import MIRNode, ParamMIR, StmtMIR, ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class FunctionMIR(StmtMIR):
    id: int
    args: list[ParamMIR] = dc_field(default_factory=list)
    body: list[StmtMIR] = dc_field(default_factory=list)

    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class ReturnMIR(StmtMIR):
    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class DeclareMIR(StmtMIR):
    target: int
    value: ExprMIR
    type: Type


@dataclass(slots=True, repr=False, kw_only=True)
class AssignMIR(StmtMIR):
    target: int
    value: ExprMIR


@dataclass(slots=True, repr=False, kw_only=True)
class StmtExprMIR(StmtMIR):
    expr: ExprMIR
