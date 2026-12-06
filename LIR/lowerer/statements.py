from HIR.irs import BlockIR, FunctionIR, ReturnIR, StmtIR, StmtExprIR
from utils.errors import NidavellirError, NidavellirNameError
from utils.traversal import v_args, vc_args

from ..lirs import Alloca, Function, Return, Store, Jump
from .base import LIRLowerer
from .buffer import InstructionBuffer


@vc_args(ctx=True)
class Statements(LIRLowerer):
    __only_namespace__ = True
    targets = (StmtIR,)

    @v_args(childs=True)
    def visit_DeclareIR(self, node, childs):
        sequence = InstructionBuffer()

        alloca = Alloca(id=self.alloc(), type=node.type)
        sequence.append(alloca)

        value = self.materialize(childs.value, sequence)
        sequence.append(Store(pointer=alloca, value=value))

        self.scope_manager.add(childs.target, alloca)
        self.block_manager.add_sequence(sequence)

        return sequence

    @v_args(childs=True)
    def visit_AssignIR(self, node, childs):
        target = childs.target

        if isinstance(target, str):
            try:
                target = self.scope_manager.get(target)
            except KeyError:
                raise NidavellirNameError(f"Variable '{target}' not found") from None

        store = Store(
            pointer=target,
            value=self.materialize(childs.value),
        )
        self.block_manager.add_instruction(store)

        return store

    @v_args(childs=True)
    def visit_FunctionIR(self, node, childs):
        if self.block_manager.has_open_block():
            self.block_manager.terminate(Return(value=None))

        for index, arg in enumerate(childs.args):
            arg.index = index

        func = Function(
            name=node.name,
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
            self.scope_manager.add_function(node.name, func)

        return func

    @v_args(childs=True)
    def visit_ReturnIR(self, node, childs):
        value = childs.value

        if value is not None:
            value = self.materialize(value)

        return self.block_manager.rreturn(value)

    @v_args(childs=True)
    def visit_StmtExprIR(self, node, childs):
        return childs.expr

    @v_args(childs=True)
    def visit_BlockIR(self, node, childs):
        return childs.body

    @v_args(childs=True)
    def visit_WhileIR(self, node, childs):
        body_blocks = self.block_manager.current_block
        cond_block = self.block_manager.create_block()
        next_block = self.block_manager.create_block()

        self.block_manager.switch_block(cond_block)

        self.block_manager.branch(childs.cond, body_blocks, next_block)

        self.block_manager.switch_block(body_blocks)

        self.block_manager.jump(cond_block.id)

        self.block_manager.switch_block(next_block)
        return Alloca(id=self.alloc(), type=node.type)
