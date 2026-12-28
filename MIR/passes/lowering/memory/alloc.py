from utils.rewriter import Lift, Rewriter
from utils import VisitDispatcher
from language.states.escape import EscapeState
from language.types import *
from ....mirs import *
from ....storage import MemoryPreference
from ....analyses import require_analyzer, EscapeAnalyzer, LifetimeAnalyzer


@require_analyzer((EscapeAnalyzer, LifetimeAnalyzer))
class AllocationPass(VisitDispatcher, Rewriter):
    targets = (ConstantMIR, DataslotCreateMIR)
    statement_types = (StmtMIR,)

    def __post_init__(self, *a):
        result = self.ctx.get("mir_analyze_result")
        assert result is not None

        self.escape_result = result.escape
        assert self.escape_result is not None

        self.id_alloc = self.ctx["id_alloc"].alloc

    def _kind_of(self, node):
        assert self.escape_result is not None

        if self.escape_result.returns_node_for_node(node):
            return MemoryPreference.HEAP

        if self.escape_result.get_expr_for_node(node) is EscapeState.NO_ESCAPE:
            return MemoryPreference.STACK

        return MemoryPreference.HEAP

    def _stack_alloc(self, id, type, zeroed=True):
        return AllocMIR(
            target=id,
            kind=MemoryPreference.STACK,
            zeroed=zeroed,
            type=type,
        )

    def _heap_alloc(self, id, type, zeroed=True):
        return AllocMIR(
            target=id,
            kind=MemoryPreference.HEAP,
            zeroed=zeroed,
            type=type,
        )

    def _set_default(self, alloc: int | AllocMIR, default):
        id = alloc.target if isinstance(alloc, AllocMIR) else alloc

        return StoreMIR(target=id, value=default)

    def visit_ConstantMIR(self, node):
        id = self.id_alloc()

        if self._kind_of(node) is MemoryPreference.HEAP:
            alloc = self._heap_alloc(id, node.type, False)
        else:
            alloc = self._stack_alloc(id, node.type, False)

        set_def = self._set_default(alloc, node)
        var = VariableMIR(target=id, type=node.type)

        return Lift((alloc, set_def), var)

    def visit_DataslotCreateMIR(self, node):
        node.mem_strategy = self._kind_of(node)
        return node
