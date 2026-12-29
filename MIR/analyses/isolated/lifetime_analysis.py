from types import MappingProxyType

from language.types import FunctionRefType, ClassRefType, DataslotRefType

from ...mirs import *
from ...result import LifetimeResult, MIRAnalyzerResult
from ..analyze import require_analyzer
from ..shared.use_def_analysis import UseDefAnalyzer
from .alias_analysis import AliasAnalyzer
from .escape_analysis import EscapeAnalyzer
from .lifetime_keys import *


class LifetimeAnalysis:
    def __init__(self, usedef):
        self.usedef = usedef
        self.memstate = {}
        self.references = {}

    def allocate(self, allocation_id, node_ptr):
        assert allocation_id not in self.memstate

        self.memstate[allocation_id] = ReservedMemState(alloc_ptr=node_ptr)

    def _is_used(self, target_id):
        return any(
            definition.uses for definition in self.usedef.defs.get(target_id, ())
        )

    def _resolve_allocation(self, allocation_id):
        return self.references.get(allocation_id, allocation_id)

    def bind(self, target_id, allocation_id, node_ptr):
        allocation_id = self._resolve_allocation(allocation_id)

        assert allocation_id in self.memstate, self.memstate

        self.unbind(target_id, node_ptr)

        state = self.memstate[allocation_id]

        if not self._is_used(target_id):
            if state.ref_count == 0:
                state.after_free = node_ptr
                state.free_target = target_id
            return

        state.ref_count += 1
        self.references[target_id] = allocation_id

    def unbind(self, target_id, node_ptr):
        allocation_id = self.references.get(target_id)

        if allocation_id is None:
            return

        state = self.memstate[allocation_id]
        state.ref_count -= 1

        del self.references[target_id]

        assert state.ref_count >= 0

        if state.ref_count == 0 and node_ptr is not None:
            state.after_free = node_ptr
            state.free_target = target_id

    def use(self, target_id):
        allocation_id = self._resolve_allocation(target_id)

        assert allocation_id in self.memstate

        state = self.memstate[allocation_id]
        assert state.after_free is None

        return allocation_id


@require_analyzer((EscapeAnalyzer, UseDefAnalyzer, AliasAnalyzer))
class TimelineScheduler:
    def __init__(self, ctx):
        self.analyze_result = ctx["mir_analyze_result"]

        self.usedef = self.analyze_result.usedef
        self.alias = self.analyze_result.alias

        self.last_uses = self._collect_last_uses()
        self.return_ptrs = set()

        self.lifetime = LifetimeAnalysis(self.usedef)

    def _collect_last_uses(self):
        return {
            id(definition.uses[-1])
            for definitions in self.usedef.defs.values()
            for definition in definitions
            if definition.uses
        }

    def _resolve_call_roots(self, target_id):
        return tuple(
            root
            for root in self.alias.resolve(target_id)
            if root != target_id and root in self.lifetime.memstate
        )

    def _visit_call(self, target_id, node_ptr, allocate_if_missing):
        roots = self._resolve_call_roots(target_id)

        if roots:
            for root in roots:
                self.lifetime.bind(target_id, root, node_ptr)
        elif allocate_if_missing and target_id not in self.lifetime.memstate:
            self.lifetime.allocate(target_id, node_ptr)

    def _visit_variable_binding(self, target_id, value, node_ptr):
        if isinstance(value, VariableMIR):
            self.lifetime.bind(target_id, value.target, node_ptr)

    def visit_AllocMIR(self, node):
        self.lifetime.allocate(node.target, id(node))

    def visit_ParamMIR(self, node):
        self.lifetime.allocate(node.id, id(node))

    def visit_DeclareMIR(self, node):
        if isinstance(node.value, CallMIR):
            self._visit_call(node.target, id(node), True)
            return

        if isinstance(node.value, DataslotCreateMIR):
            if node.target not in self.lifetime.memstate:
                self.lifetime.allocate(node.target, id(node))
            return

        self._visit_variable_binding(node.target, node.value, id(node))

    def visit_AssignMIR(self, node):
        if isinstance(node.value, CallMIR):
            self._visit_call(node.target, id(node), False)
            return

        self._visit_variable_binding(node.target, node.value, id(node))

    def visit_ReturnMIR(self, node):
        if isinstance(node.value, VariableMIR):
            self.return_ptrs.add(id(node.value))

    def visit_VariableMIR(self, node):
        if isinstance(
            node.type,
            (FunctionRefType, ClassRefType, DataslotRefType),
        ):
            return

        node_ptr = id(node)

        if node_ptr in self.return_ptrs:
            self.lifetime.unbind(node.target, None)
        elif node_ptr in self.last_uses:
            self.lifetime.unbind(node.target, node_ptr)
        else:
            self.lifetime.use(node.target)

    def finalize(self, *args):
        memstate = MappingProxyType(
            {
                allocation_id: ReservedMemState(
                    alloc_ptr=state.alloc_ptr,
                    after_free=state.after_free,
                    free_target=state.free_target,
                    ref_count=state.ref_count,
                )
                for allocation_id, state in self.lifetime.memstate.items()
            }
        )

        references = MappingProxyType(dict(self.lifetime.references))

        return MIRAnalyzerResult(
            lifetime=LifetimeResult(
                memstate=memstate,
                references=references,
            )
        )
