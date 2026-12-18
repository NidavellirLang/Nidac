from ...mirs import *
from utils.errors import *


class ExprWalker:
    def visit_ParameterIR(self, node):
        assert node.type is not None

        return ParamMIR(id=node.node_id, type=node.type, default=None)

    def visit_BinaryOpIR(self, node):
        assert node.type is not None

        return BinaryOpMIR(
            left=self.lower_expr(node.left),
            op=node.op,
            right=self.lower_expr(node.right),
        )

    def visit_VariableIR(self, node):
        assert node.type is not None
        sym = self.get_symbol(node)
        lookup = sym.lookup
        assert lookup is not None

        return VariableMIR(target=lookup.node_id, type=node.type)

    def visit_CallIR(self, node):
        assert node.type is not None

        return CallMIR(
            callee=self.lower_expr(node.target),
            args=[self.lower_expr(arg) for arg in node.args],
        )

    # constants

    def constant(self, node):
        assert node.type is not None

        return ConstantMIR(value=node.value, type=node.type)

    def visit_NumberIR(self, node):
        return self.constant(node)

    def visit_StringLiteralIR(self, node):
        return self.constant(node)

    def visit_BooleanIR(self, node):
        return self.constant(node)
