from .base import LIRLowerer
from utils.traversal import vc_args, v_args
from semantic.symbol_types import *
from HIR.irs import *
from ..lirs import *


@vc_args(ctx=True)
class Expressions(LIRLowerer):
    __only_namespace__ = True
    targets = (ExprIR,)

    def visit(self, node):
        return node

    def visit_IdentifierIR(self, node):
        return node.name

    def visit_NumberIR(self, node):
        return Constant(value=node.value, type=node.type, id=self.alloc())

    def visit_BooleanIR(self, node):
        return Constant(value=node.value, type=node.type, id=self.alloc())

    def _load_arg_instructions(self, args: list[Instruction]):
        main_sequence = LIRSequence()
        args_ops = []

        for arg in args:
            if isinstance(arg, Instruction):
                main_sequence.append(
                    load := Load(pointer=arg, type=arg.type, id=self.alloc())
                )
                args_ops.append(load)

            else:
                args_ops.append(arg)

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

    def visit_VariableIR(self, node):
        name = node.name
        if isinstance(name, IdentifierSymbol):
            name = name.name
            return self.scope_manager.get(name)
        else:
            raise NotImplementedError
