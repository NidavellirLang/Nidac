from ..mirs import *
from utils.errors import *


class ExprWalker:
    def visit_NumberIR(self, node):
        return self.allocs.constant(node.value, node.type)

    def visit_StringLiteralIR(self, node):
        return self.allocs.constant(node.value, node.type)

    def visit_BooleanIR(self, node):
        return self.allocs.constant(node.value, node.type)

    def visit_VariableIR(self, node):
        value = self.allocs.load(node.name)

        if isinstance(value, Load):
            self.emit(value)

        return value

    def visit_CallIR(self, node):
        function = self.lower_expr(node.target)
        args = [self.lower_expr(arg) for arg in node.args]

        call = Call(
            function=function,
            args=args,
            type=node.type,
            id=self.allocs.temp(),
        )
        self.emit(call)

        return call

    def visit_IntrinsicCallIR(self, node):
        args = [self.lower_expr(arg) for arg in node.args]

        call = IntrinsicCall(
            intrinsic=node.intrinsic,
            args=args,
            type=node.type,
            id=self.allocs.temp(),
        )
        self.emit(call)

        return call

    def visit_BinaryOpIR(self, node):
        left = self.lower_expr(node.left)
        right = self.lower_expr(node.right)

        return Binary(
            left=left,
            op=node.op,
            right=right,
        )

    def visit_UnaryOpIR(self, node):
        value = self.lower_expr(node.value)

        return Unary(
            op=node.op,
            value=value,
        )
