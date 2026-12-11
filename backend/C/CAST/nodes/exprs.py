from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from language.types import Type
from language.binaryops import BinaryOp
from .main import CNode, CExpr, DATACLASS_ARGS


@dataclass(**DATACLASS_ARGS)
class CNumber(CExpr):
    value: int
    type: Type


@dataclass(**DATACLASS_ARGS)
class CFloat(CExpr):
    value: float
    type: Type


@dataclass(**DATACLASS_ARGS)
class CString(CExpr):
    value: str
    type: Type


@dataclass(**DATACLASS_ARGS)
class CBool(CExpr):
    value: bool
    type: Type


@dataclass(**DATACLASS_ARGS)
class CNone(CExpr):
    type: Type | None = None


@dataclass(**DATACLASS_ARGS)
class CVariable(CExpr):
    name: str


@dataclass(**DATACLASS_ARGS)
class CCall(CExpr):
    callee: CExpr
    args: tuple[CExpr] = ()


@dataclass(**DATACLASS_ARGS)
class CIdentifier(CExpr):
    name: str


@dataclass(**DATACLASS_ARGS)
class CBinaryOp(CExpr):
    left: CExpr
    right: CExpr
    op: BinaryOp


@dataclass(**DATACLASS_ARGS)
class CFieldAccess(CExpr):
    target: CExpr
    access: int


@dataclass(**DATACLASS_ARGS)
class CInstance(CExpr):
    fields: dict[int, CExpr] = dc_field(default_factory=dict)


@dataclass(**DATACLASS_ARGS)
class CHeapAlloc(CExpr):
    alloc_type: Type
    zeroed: bool = True
