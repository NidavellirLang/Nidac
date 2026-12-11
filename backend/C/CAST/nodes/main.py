from __future__ import annotations

from dataclasses import dataclass
from utils.tree_utils import TreeReprMixin
from types import MappingProxyType

DATACLASS_ARGS = MappingProxyType(
    {
        "frozen": True,
        "slots": True,
        "kw_only": True,
        "repr": False,
    }
)


@dataclass(**DATACLASS_ARGS)
class CNode(TreeReprMixin):
    pass


@dataclass(**DATACLASS_ARGS)
class CExpr(CNode):
    pass


@dataclass(**DATACLASS_ARGS)
class CStmt(CNode):
    pass


@dataclass(**DATACLASS_ARGS)
class CDecl(CNode):
    pass


@dataclass(**DATACLASS_ARGS)
class CBlock(CNode):
    label: str
    body: tuple[CNode]


@dataclass(**DATACLASS_ARGS)
class CGroup(CNode):
    body: tuple[CNode]
