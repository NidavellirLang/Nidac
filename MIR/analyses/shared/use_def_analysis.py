from types import MappingProxyType

from .use_def_keys import DefinitionKey
from ...mirs import *
from ...result import MIRAnalyzerResult, UseDefResult
from language.types import ClassRefType, DataslotRefType, FunctionRefType
from utils.traversal import iter_children


class UseDefAnalyzer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.defs = {}
        self._undefined = set()
        self._seen = set()

    def _use(self, ids, node):
        if id(node) in self._seen:
            return

        chain = self.defs.get(ids)

        if chain is None:
            if isinstance(
                getattr(node, "type", None),
                (FunctionRefType, ClassRefType, DataslotRefType),
            ):
                return

            chain = self.defs[ids] = [DefinitionKey(declare=None)]
            self._undefined.add(ids)

        self._seen.add(id(node))
        chain[-1].uses.append(node)

    def _define(self, ids, node):
        if ids in self._undefined:
            chain = self.defs[ids]

            if len(chain) == 1 and chain[0].declare is None:
                chain[0].declare = node
                self._undefined.discard(ids)
                return

        self.defs.setdefault(ids, []).append(DefinitionKey(declare=node))

    def _use_in(self, node):
        if isinstance(node, VariableMIR):
            self._use(node.target, node)

        for _, child in iter_children(node):
            for item in (
                child
                if isinstance(child, list)
                else list(child.values())
                if isinstance(child, dict)
                else [child]
            ):
                self._use_in(item)

    def visit_ParamMIR(self, node):
        self._define(node.id, node)

    def visit_DeclareMIR(self, node):
        self._use_in(node.value)
        self._define(node.target, node)

    def visit_DeclareOnlyMIR(self, node):
        self._define(node.target, node)

    def visit_GlobalDeclareMIR(self, node):
        self._use_in(node.value)
        self._define(node.target, node)

    def visit_AllocMIR(self, node):
        self._define(node.target, node)

    def visit_StoreMIR(self, node):
        # AllocMIR already defines the id; StoreMIR only initializes
        # that storage, so it records value uses but is not a new def.
        self._use_in(node.value)

    def visit_GlobalAssignMIR(self, node):
        self._use_in(node.value)
        self._define(node.target, node)

    def visit_AssignMIR(self, node):
        self._use_in(node.value)
        self._define(node.target, node)

    def visit_VariableMIR(self, node):
        self._use(node.target, node)

    def visit_BoundBoxCreate(self, node):
        self._use(node.receiver, node)

    def visit_BoundBoxGetReceiver(self, node):
        self._use(node.bound_box, node)

    def visit_BoundBoxGetMethod(self, node):
        self._use(node.bound_box, node)

    def finalize(self, *a):
        assert not self._undefined, (
            f"Use of undefined id(s): {sorted(self._undefined)}"
        )

        defs = MappingProxyType(
            {
                ids: tuple(
                    DefinitionKey(declare=definition.declare, uses=list(definition.uses))
                    for definition in chain
                )
                for ids, chain in self.defs.items()
            }
        )

        return MIRAnalyzerResult(usedef=UseDefResult(defs=defs))
