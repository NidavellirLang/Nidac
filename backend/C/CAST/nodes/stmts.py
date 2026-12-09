from dataclasses import dataclass, field as dc_field
from .main import CNode, CExpr, CStmt, DATACLASS_ARGS


@dataclass(**DATACLASS_ARGS)
class CExprStmt(CStmt):
    expr: CNode


@dataclass(**DATACLASS_ARGS)
class CAssignment(CStmt):
    name: str
    value: CExpr


@dataclass(**DATACLASS_ARGS)
class CReturn(CStmt):
    value: CExpr | None = None
