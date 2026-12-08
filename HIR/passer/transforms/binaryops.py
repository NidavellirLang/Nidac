from ..transformer import IRTransform
from ...irs import *
from language.binaryops import BinaryOp, UnaryOp


class BinaryOpPasser(IRTransform):
    """Desugar negated comparisons into ``not`` over the positive form.
    Operator implementations (e.g. string runtime ops) belong to LIR."""

    targets = (BinaryOpIR,)

    def visit(self, node):
        if isinstance(node, BinaryOpIR) and node.op in (BinaryOp.IS_NOT, BinaryOp.NOT_IN):
            op = BinaryOp.IS if node.op is BinaryOp.IS_NOT else BinaryOp.IN

            return UnaryOpIR(
                op=UnaryOp.NOT,
                value=BinaryOpIR(left=node.left, right=node.right, op=op, type=node.type),
                type=node.type,
            )

        return node
