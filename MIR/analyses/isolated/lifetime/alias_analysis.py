from types import MappingProxyType

from language.types import *

from ....mirs import *
from ....result import MIRAnalyzerResult


class AliasAnalyzer:
    def __init__(self, ctx):
        self.ctx = ctx
        self._allocs = {}
        self._referances = {}

    def _value_resolver(self, node):
        if isinstance(node, CallMIR):
            return self._call_root(node)

        target_id = node.target
        if target_id in self._referances:
            return list(self._referances[target_id])
        elif target_id in self._allocs:
            return [target_id]

        assert 0

    def _resolve(self, target_id, value):
        roots = self._value_resolver(value)

        if not roots:
            return

        referances = self._referances.setdefault(target_id, [])

        for root in roots:
            if root not in referances:
                referances.append(root)

    def _callee_id(self, callee):
        if isinstance(callee, BoundMethodMIR):
            return callee.target

        if isinstance(callee.type, DataslotRefType):
            return callee.type.dataslot_id

        if isinstance(callee.type, (FunctionRefType, BoundFunctionRefType)):
            return callee.type.function_id

        return None

    def _call_root(self, node):
        function_id = self._callee_id(node.callee)

        if function_id is None:
            return []

        fn = (self.ctx.get("mir_index") or {}).get(function_id)

        if not isinstance(fn, FunctionMIR):
            return []

        roots = []

        for stmt in fn.body:
            if isinstance(stmt, ReturnMIR) and isinstance(
                stmt.value, (VariableMIR, CallMIR)
            ):
                for root in self._value_resolver(stmt.value):
                    if root not in roots:
                        roots.append(root)

        return roots

    def visit_ParamMIR(self, node):
        self._allocs[node.id] = node

    def visit_AllocMIR(self, node):
        self._allocs[node.target] = node

    def visit_DeclareMIR(self, node):
        if not isinstance(node.value, (VariableMIR, CallMIR)):
            return

        self._resolve(node.target, node.value)

    def visit_AssignMIR(self, node):
        if not isinstance(node.value, (VariableMIR, CallMIR)):
            return

        self._resolve(node.target, node.value)

    def visit_CallMIR(self, node):
        function_id = self._callee_id(node.callee)

        if function_id is None:
            return

        fn = (self.ctx.get("mir_index") or {}).get(function_id)

        if not isinstance(fn, FunctionMIR):
            return

        params = fn.args

        if isinstance(node.callee.type, BoundFunctionRefType) and not isinstance(
            node.callee, BoundBoxGetMethod
        ):
            params = params[1:]

        for arg, param in zip(node.args, params):
            if not isinstance(arg, VariableMIR):
                continue

            self._resolve(param.id, arg)

    # PUBLIC API

    def get_alloc(self, ref_id):
        return self._referances.get(ref_id)

    def get_referances(self, alloc_id):
        referances = []
        for id, alloc in self._referances.items():
            if alloc == alloc_id:
                referances.append(id)

        return referances
