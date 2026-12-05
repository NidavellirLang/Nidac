from .base import LIRLowerer
from utils.traversal import vc_args, v_args
from utils.errors import *
from semantic.symbol_types import *
from HIR.irs import *
from ..lirs import *


@vc_args(ctx=True)
class Expressions(LIRLowerer):
    __only_namespace__ = True
    targets = (ExprIR,)

    # def visit(self, node):
    #     return node

    def visit_IdentifierIR(self, node):
        if node.name is None:
            raise NidavellirInternalError("name is None", node.ast_node.line)

        return node.name

    def visit_NumberIR(self, node):
        return Constant(value=node.value, type=node.type, id=self.alloc())

    def visit_BooleanIR(self, node):
        return Constant(value=node.value, type=node.type, id=self.alloc())

    def visit_StringLiteralIR(self, node):
        return Constant(value=node.value, type=node.type, id=self.alloc())

    def visit_NoneIR(self, node):
        return Constant(value=None, type=node.type, id=self.alloc())

    def visit_ParameterIR(self, node):
        arg = FunctionArg(name=node.name, type=node.type, id=self.alloc())
        self.scope_manager.add(node.name, arg)
        return arg

    def _load_arg_instructions(self, args: list[Instruction]):
        main_sequence = LIRSequence()
        args_ops = []

        for arg in args:
            self.resolve_argument(arg, main_sequence)

        return main_sequence, args_ops

    @v_args(childs=True, parent=True)
    def visit_CallIR(self, node, childs, parent):
        sequence, args = self._load_arg_instructions(childs.args)

        call = Call(
            function=childs.target,
            args=args,
            type=node.type,
        )

        sequence.append(call)

        if isinstance(parent.this, StmtExprIR):
            self.block_manager.add_sequence(sequence)

        return call

    @v_args(childs=True)
    def visit_BinaryOpIR(self, node, childs):
        cls = None
        if node.op in BinaryOp.compare_ops():
            cls = Compare
        else:
            cls = Binary

        binary_op = cls(
            op=node.op,
            left=childs.left,
            right=childs.right,
            id=self.alloc(),
            type=node.type,
        )

        return binary_op

    @v_args(childs=True)
    def visit_UnaryOpIR(self, node, childs):
        unary_op = Unary(
            op=node.op,
            operand=childs.operand,
            id=self.alloc(),
            type=node.type,
        )

        return unary_op

    def visit_VariableIR(self, node):
        name = node.name
        if isinstance(name, IdentifierIR):
            name = name.name
            target = self.scope_manager.get(name)
            if target is None:
                raise NidavellirNameError(f"Variable '{name}' not found")

            return target
        else:
            raise NotImplementedError(type(name))
