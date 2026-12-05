from dataclasses import dataclass
from typing import ClassVar

from utils.tree_utils import TreeReprMixin


@dataclass(slots=True, repr=False, kw_only=True)
class LIRNode(TreeReprMixin):
    __children__: ClassVar[tuple[str, ...]] = ()
