from .base import LIRLowerer
from utils.traversal import vc_args, v_args
from utils.errors import *
from HIR.irs import *
from ..lirs import *


@vc_args(ctx=True)
class Statements(LIRLowerer):
    __only_namespace__ = True
    targets = (StmtIR,)

    @v_args(childs=True)
    def visit_DeclareIR(self, node, childs):
        sequence = LIRSequence()
        sequence.append(
            alloca := Alloca(id=self.alloc(), type=node.type),
        )
        sequence.append(
            Store(value=childs.value, pointer=alloca),
        )

        self.scope_manager.add(childs.target, alloca)
        self.block_manager.add_sequence(sequence)
        return sequence

    @v_args(childs=True)
    def visit_AssignIR(self, node, childs):
        # raise Exception(childs)
        st = Store(value=childs.value, pointer=childs.target)
        self.block_manager.add_instruction(st)
        return st

    @v_args(childs=True)
    def visit_FunctionIR(self, node, childs):
        func = Function(
            name=node.name.name,
            args=childs.args,
            blocks=self.block_manager.clear_and_get_blocks(),
            type=node.type,
        )

        if node.is_main_func:
            if self.module.initializer is not None:
                raise NidavellirError("Main function already defined")

            self.module.initializer = func
        else:
            self.module.functions.append(func)
            self.scope_manager.add_function(node.name.name, func)

    @v_args(childs=True)
    def visit_ReturnIR(self, node, childs):
        main_sequence = LIRSequence()
        val = None
        if isinstance(childs.value, Instruction):
            main_sequence.append(
                load := Load(
                    pointer=childs.value, type=childs.value.type, id=self.alloc()
                )
            )
            val = load

        else:
            val = childs.value

        self.block_manager.terminate(ret := Return(value=val))
        return ret

    @v_args(childs=True)
    def visit_StmtExprIR(self, node, childs):
        return childs.expr

    @v_args(childs=True)
    def visit_BlockIR(self, node, childs):
        return childs.body

    def visit(self, node):
        print(type(node))
        return node
