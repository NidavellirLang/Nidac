from ...result import DeclareResult, MIRAnalyzerResult
from language.types import FunctionRefType


class DeclarationAnalyzer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.declared = set()
        self.required_declarations = set()

    def visit_FunctionMIR(self, node):
        self.declared.add(node.id)

    # Handles both function call callees and direct function references (e.g. a = funcname).
    def visit_VariableMIR(self, node):
        if isinstance(node.type, FunctionRefType) and node.target not in self.declared:
            self.required_declarations.add(node.target)

    def finalize(self):
        return MIRAnalyzerResult(
            declare=DeclareResult(frozenset(self.required_declarations))
        )
