from utils.tree_utils import TreeReprMixin
from dataclasses import dataclass


@dataclass(frozen=True, slots=True, repr=False)
class EscapeResult(TreeReprMixin):
    pass


@dataclass(frozen=True, slots=True, repr=False)
class LifetimeResult(TreeReprMixin):
    pass


@dataclass(slots=True, repr=False)
class MIRResult(TreeReprMixin):
    escape: EscapeResult | None = None
    lifetime: LifetimeResult | None = None
