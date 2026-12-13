from dataclasses import dataclass
from typing import ClassVar

from utils.tree_utils import TreeReprMixin


@dataclass(slots=True, repr=False, kw_only=True)
class NodeLIR(TreeReprMixin):
    __children__ = ()

    #: ``entry_block`` aliases a ``blocks`` member; show its header only.
    _tree_ref_fields = ("entry_block",)
