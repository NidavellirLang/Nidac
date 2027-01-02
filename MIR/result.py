from __future__ import annotations

from utils.tree_utils import TreeReprMixin
from dataclasses import dataclass, field as dc_field
from language.states.escape import EscapeState

from typing import TYPE_CHECKING, Mapping

if TYPE_CHECKING:
    from .analyses.shared.use_def_keys import DefinitionKey
    from .analyses.isolated.lifetime.lifetime_keys import ReservedMemState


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
    """Snapshot of allocation lifetimes: ``memstate`` maps allocation
    ids to their alloc/after-free node ptrs and ref counts;
    ``references`` maps still-bound variable ids to allocations.
    """

    memstate: Mapping[int, ReservedMemState] = dc_field(default_factory=dict)
    references: Mapping[int, int] = dc_field(default_factory=dict)

    def get(self, allocation_id: int) -> ReservedMemState | None:
        return self.memstate.get(allocation_id)

    def is_free(self, allocation_id: int) -> bool:
        state = self.get(allocation_id)

        return state is not None and state.after_free is not None


@dataclass(frozen=True, slots=True, repr=False)
class UseDefResult(TreeReprMixin):
    defs: Mapping[int, tuple[DefinitionKey, ...]] = dc_field(default_factory=dict)


@dataclass(frozen=True, slots=True, repr=False)
class AliasResult(TreeReprMixin):
    """Snapshot mapping variable ids to candidate root (allocation)
    ids, in bind-history order (may-alias). ``resolve`` follows
    chains and flattens candidates; unknown ids resolve to
    themselves. Flow-insensitive: which candidate is active at a
    given use is lifetime's business, not decided here.
    """

    aliases: Mapping[int, tuple[int, ...]] = dc_field(default_factory=dict)

    def resolve(self, value_id: int, _seen=None) -> tuple[int, ...]:
        if _seen is None:
            _seen = set()

        if value_id in _seen or value_id not in self.aliases:
            return (value_id,)

        _seen = _seen | {value_id}
        roots = []

        for root in self.aliases[value_id]:
            for resolved in self.resolve(root, _seen):
                if resolved not in roots:
                    roots.append(resolved)

        return tuple(roots)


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
    alias: AliasResult | None = None
    bound_method: BoundMethodRessult | None = None
