from dataclasses import dataclass
from utils.tree_utils import TreeReprMixin


@dataclass(slots=True, repr=False, kw_only=True)
class ReservedMemState(TreeReprMixin):
    alloc_ptr: int
    after_free: int = None
    free_target: int = None
    ref_count: int = 0
