from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from language.types import Type
from .main import CNode, CDecl, CExpr, CBlock, DATACLASS_ARGS


@dataclass(**DATACLASS_ARGS)
class CFunctionDecl(CDecl):
    name: str
    params: tuple[CParam]
    body: tuple[CBlock]
    return_type: Type


@dataclass(**DATACLASS_ARGS)
class CVariableDecl(CDecl):
    name: str
    type: Type


@dataclass(**DATACLASS_ARGS)
class CParam(CNode):
    name: str
    type: Type
