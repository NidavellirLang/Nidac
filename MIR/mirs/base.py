from dataclasses import dataclass, field as dc_field
from utils.tree_utils import TreeReprMixin


@dataclass(slots=True, repr=False, kw_only=True)
class MIRNode(TreeReprMixin):
    pass
