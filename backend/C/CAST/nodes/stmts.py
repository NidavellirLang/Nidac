from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from .main import CNode, CExpr, CStmt, DATACLASS_ARGS


@dataclass(**DATACLASS_ARGS)
class CExprStmt(CStmt):
    expr: CNode


@dataclass(**DATACLASS_ARGS)
class CFieldAssign(CStmt):
    target: CExpr
    access: int
    value: CExpr


@dataclass(**DATACLASS_ARGS)
class CAssignment(CStmt):
    name: str
    value: CExpr


@dataclass(**DATACLASS_ARGS)
class CReturn(CStmt):
    value: CExpr | None = None


@dataclass(**DATACLASS_ARGS)
class CGoto(CStmt):
    target: str


@dataclass(**DATACLASS_ARGS)
class CIf(CStmt):
    condition: CExpr
    body: tuple[CStmt]
    elifs: tuple[CElseIf] = dc_field(default_factory=tuple)
    elses: CElse = None


@dataclass(**DATACLASS_ARGS)
class CElseIf(CStmt):
    condition: CExpr
    body: tuple[CStmt]


@dataclass(**DATACLASS_ARGS)
class CElse(CStmt):
    body: tuple[CStmt]


@dataclass(**DATACLASS_ARGS)
class CGroup(CStmt):
    body: tuple[CNode]
