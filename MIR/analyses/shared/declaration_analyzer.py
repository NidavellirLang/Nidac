from ...mirs.exprs import BoundMethodMIR
from ...result import DeclareResult, MIRAnalyzerResult
from language.types import BoundFunctionRefType, FunctionRefType


class DeclarationAnalyzer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.declared = set()
        self.required_declarations = set()

    def visit_FunctionMIR(self, node):
        self.declared.add(node.id)

    # Handles both function call callees and direct function references (e.g. a = funcname).
    # Bound refs are excluded: for them ``target`` is the holding
    # variable, not the method -- the method is recorded where the
    # BoundMethodMIR is created (see below).
    def visit_VariableMIR(self, node):
        if (
            isinstance(node.type, FunctionRefType)
            and not isinstance(node.type, BoundFunctionRefType)
            and node.target not in self.declared
        ):
            self.required_declarations.add(node.target)

    def visit_BoundMethodMIR(self, node):
        if node.target not in self.declared:
            self.required_declarations.add(node.target)

    def finalize(self):
        assert 0
        return MIRAnalyzerResult(
            declare=DeclareResult(frozenset(self.required_declarations))
        )
