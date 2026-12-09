from dataclasses import dataclass, field as dc_field
from language.types import Type
from .main import CNode, CExpr, DATACLASS_ARGS


@dataclass(**DATACLASS_ARGS)
class CNumber(CExpr):
    value: int
    type: Type


@dataclass(**DATACLASS_ARGS)
class CVariable(CExpr):
    name: str
