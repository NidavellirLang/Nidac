from dataclasses import dataclass
from language.types import IntrinsicCallableType
from utils.tree_utils import TreeReprMixin


@dataclass(frozen=True, slots=True)
class IntrinsicDefinition(TreeReprMixin):
    name: str
    type: IntrinsicCallableType
