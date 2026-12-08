from dataclasses import dataclass
from typing import ClassVar

from utils.tree_utils import TreeReprMixin


@dataclass(slots=True, repr=False, kw_only=True)
class LIRNode(TreeReprMixin):
    __children__: ClassVar[tuple[str, ...]] = ()

    #: ``entry_block`` aliases a ``blocks`` member; show its header only.
    _tree_ref_fields: ClassVar[tuple[str, ...]] = ("lookup", "uses", "entry_block")
