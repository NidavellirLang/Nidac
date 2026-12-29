from utils.rewriter import Lift, ReplaceMany, Rewriter
from utils import VisitDispatcher
from language.states.escape import EscapeState
from language.types import *
from ....mirs import *
from ....mirs.base import ModuleMIR
from ....storage import MemoryPreference
from ....analyses import (
    require_analyzer,
    AliasAnalyzer,
    EscapeAnalyzer,
    LifetimeAnalyzer,
)


@require_analyzer((LifetimeAnalyzer, EscapeAnalyzer))
class DeallocationPass(VisitDispatcher, Rewriter):
    __allow_generic__ = True

    targets = (AllocMIR, VariableMIR, StmtMIR)
    statement_types = (StmtMIR,)

    def __post_init__(self, *a):
        result = self.ctx.get("mir_analyze_result")
        assert result is not None

        self.lifetime_result = result.lifetime
        assert self.lifetime_result is not None

        self.escape_result = result.escape
        assert self.escape_result is not None

        self._allocs = {}
        self._pending_frees = []
        self._free_map = {}

        for allocation_id, state in self.lifetime_result.memstate.items():
            if state.after_free is None:
                continue

            if self.escape_result.get(allocation_id) is EscapeState.ESCAPES:
                continue

            self._free_map.setdefault(state.after_free, []).append(allocation_id)

    def visit_AllocMIR(self, node):
        self._allocs[id(node)] = node

        return node

    def _queue_frees(self, ptr):
        for allocation_id in self._free_map.get(ptr, ()):
            state = self.lifetime_result.memstate[allocation_id]
            alloc = self._allocs.get(state.alloc_ptr)

            if alloc is None:
                continue

            self._pending_frees.append(
                FreeMIR(
                    address=VariableMIR(
                        target=state.free_target
                        if state.free_target is not None
                        else allocation_id,
                        type=alloc.type,
                    ),
                    kind=alloc.kind,
                )
            )

    def generic_visit(self, node):
        if isinstance(node, VariableMIR):
            self._queue_frees(id(node))

            return node

        if isinstance(node, (FunctionMIR, ModuleMIR)):
            return node

        self._queue_frees(id(node))

        if self._pending_frees:
            frees = self._pending_frees
            self._pending_frees = []

            return ReplaceMany([node, *frees])

        return node
