from dataclasses import dataclass, field as dc_field
from typing import Mapping

from utils.tree_utils import TreeReprMixin


@dataclass(frozen=True, slots=True, repr=False)
class UndefinedRange(TreeReprMixin):
    """Range domain element for values whose bounds cannot be proven."""

    pass


UNDEFINED_RANGE = UndefinedRange()


@dataclass(frozen=True, slots=True, repr=False)
class RangeResult(TreeReprMixin):
    """Per-symbol integer ranges: ``node_id -> (lo, hi)`` or
    ``UNDEFINED_RANGE`` when no reliable bound could be proven."""

    ranges: Mapping[int, tuple[int, int] | UndefinedRange] = dc_field(
        default_factory=dict
    )

    def get(self, node_id: int) -> tuple[int, int] | UndefinedRange:
        return self.ranges.get(node_id, UNDEFINED_RANGE)


@dataclass(slots=True, repr=False)
class TypeAnalyzerResult(TreeReprMixin):
    range: RangeResult | None = None
