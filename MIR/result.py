from __future__ import annotations

from utils.tree_utils import TreeReprMixin
from dataclasses import dataclass, field as dc_field
from language.states.escape import EscapeState

from typing import TYPE_CHECKING, Mapping

if TYPE_CHECKING:
    from .analyses.shared.use_def_keys import DefinitionKey


@dataclass(frozen=True, slots=True, repr=False)
class EscapeResult(TreeReprMixin):
    """Flat escape outcome: ids are symbol ids, plus synthetic ids the
    analyzer assigned to expression nodes (``expr_ids`` maps ``id(node)``
    to them, valid while the analyzed tree is alive). Sets are unions
    over every frame, so they stay correct as module results merge.
    ``RISKED_UNKNOWN`` ids are folded into ``escaped`` (conservative).
    """

    escaped: frozenset[int] = frozenset()
    returned: frozenset[int] = frozenset()
    expr_ids: Mapping[int, int] = dc_field(default_factory=dict)

    def get(self, value_id: int) -> EscapeState:
        if value_id in self.escaped:
            return EscapeState.ESCAPES

        return EscapeState.NO_ESCAPE

    def returns(self, value_id: int) -> bool:
        return value_id in self.returned

    def get_expr_for_node(self, node) -> EscapeState:
        synth = self.expr_ids.get(id(node))

        if synth is None:
            return EscapeState.UNKNOWN

        return EscapeState.ESCAPES if synth in self.escaped else EscapeState.NO_ESCAPE

    def returns_node_for_node(self, node) -> bool:
        synth = self.expr_ids.get(id(node))
        return synth is not None and synth in self.returned


@dataclass(frozen=True, slots=True, repr=False)
class LifetimeResult(TreeReprMixin):
    pass


@dataclass(frozen=True, slots=True, repr=False)
class UseDefResult(TreeReprMixin):
    defs: Mapping[int, tuple[DefinitionKey, ...]] = dc_field(default_factory=dict)


@dataclass(frozen=True, slots=True, repr=False)
class DeclareResult(TreeReprMixin):
    required_declarations: frozenset[int]


@dataclass(frozen=True, slots=True, repr=False)
class BoundMethodRessult(TreeReprMixin):
    methods: set[int]


@dataclass(slots=True, repr=False)
class MIRAnalyzerResult(TreeReprMixin):
    escape: EscapeResult | None = None
    lifetime: LifetimeResult | None = None
    declare: DeclareResult | None = None
    usedef: UseDefResult | None = None
    bound_method: BoundMethodRessult | None = None
