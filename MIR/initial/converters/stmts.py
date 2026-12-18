from ...mirs import *
from language.types import Type
from utils.errors import *


class StmtWalker:
    def visit_FunctionIR(self, node):
        assert isinstance(node.type, Type)

        args = [self.lower_expr(arg) for arg in node.args]
        body = self.lower_suite(node.body)

        return FunctionMIR(id=node.node_id, type=node.type, args=args, body=body)

    def visit_ReturnIR(self, node):
        return ReturnMIR(value=self.lower_expr(node.value))

    def visit_DeclareIR(self, node):
        return DeclareMIR(
            target=node.node_id, type=node.type, value=self.lower_expr(node.value)
        )

    def visit_GlobalDeclareIR(self, node):
        return GlobalDeclareMIR(
            target=node.node_id, type=node.type, value=self.lower_expr(node.value)
        )

    def visit_GlobalAssignIR(self, node):
        sym = self.get_symbol(node)
        lookup = sym.declared
        assert lookup is not None
        return GlobalAssignMIR(target=lookup.node_id, value=self.lower_expr(node.value))

    def visit_AssignIR(self, node):
        sym = self.get_symbol(node)
        lookup = sym.declared
        assert lookup is not None
        return AssignMIR(target=lookup.node_id, value=self.lower_expr(node.value))

    def visit_IntrinsicCallIR(self, node):
        return IntrinsicCallMIR(
            intrinsic=node.intrinsic,
            args=[self.lower_expr(arg) for arg in node.args],
        )

    def visit_StmtExprIR(self, node):
        expr = self.lower_expr(node.expr)
        return StmtExprMIR(expr=expr)
