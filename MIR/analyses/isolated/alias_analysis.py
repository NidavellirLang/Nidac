from types import MappingProxyType

from ...mirs import *
from ...result import AliasResult, MIRAnalyzerResult


class AliasAnalyzer:
    def __init__(self, ctx):
        self.ctx = ctx
        self._allocs = {}
        self._referances = {}

    def _value_resolver(self, node):
        target_id = node.target
        if target_id in self._referances:
            return self._referances[target_id][-1]
        elif target_id in self._allocs:
            return target_id

        assert 0

    def _resolve(self, target_id, value):
        self._referances.setdefault(target_id, []).append(self._value_resolver(value))

    def visit_AllocMIR(self, node):
        self._allocs[node.target] = node

    def visit_DeclareMIR(self, node):
        if not isinstance(node.value, VariableMIR):
            return

        self._resolve(node.target, node.value)

    def visit_AssignMIR(self, node):
        if not isinstance(node.value, VariableMIR):
            return

        self._resolve(node.target, node.value)

    def finalize(self, *a):
        assert 0, f"{self._allocs}, {self._referances}"
