from HIR.irs import IdentifierIR, VariableIR
from utils.errors import NidavellirError, NidavellirNameError

from ..lirs import Alloca, Function, Store
from .lir_util import materialize


class Statements:
    def __init__(self, lowerer):
        self.lowerer = lowerer
        self.block_manager = lowerer.block_manager
        self.scope_manager = lowerer.scope_manager
        self.id_alloc = lowerer.id_alloc

    def visit_FunctionIR(self, node):
        self.block_manager.begin_function()

        args = [self.lowerer.lower_expr(arg) for arg in node.args]
        for index, arg in enumerate(args):
            arg.index = index

        self.lowerer.lower_suite(node.body)

        blocks, entry_block = self.block_manager.end_function()

        func = Function(
            name=node.name,
            args=args,
            blocks=blocks,
            entry_block=entry_block,
            type=node.type,
        )

        if node.is_main_func:
            if self.lowerer.module.initializer is not None:
                raise NidavellirError("Main function already defined")

            self.lowerer.module.initializer = func
        else:
            self.lowerer.module.functions.append(func)
            self.scope_manager.add_function(node.name, func)

        return func

    def visit_WhileIR(self, node):
        cond_block, body_block, next_block = self.block_manager.open_while()

        cond = self.lowerer.lower_expr(node.cond)
        self.block_manager.branch(cond, body_block, next_block)

        self.block_manager.switch_block(body_block)
        self.lowerer.lower_suite(node.body)

        self.block_manager.close_while()

    def visit_DeclareIR(self, node):
        alloca = Alloca(id=self.id_alloc.alloc(), type=node.type)
        value = self.lowerer.lower_expr(node.value) if node.value is not None else None

        self.block_manager.add_instruction(alloca)
        value = materialize(self.block_manager, self.id_alloc, value)
        self.block_manager.add_instruction(Store(pointer=alloca, value=value))
        self.scope_manager.add(node.target.name, alloca)

    def visit_AssignIR(self, node):
        value = self.lowerer.lower_expr(node.value)

        if isinstance(node.target, IdentifierIR):
            name = node.target.name
        elif isinstance(node.target, VariableIR):
            name = node.target.name
            if isinstance(name, IdentifierIR):
                name = name.name
        elif isinstance(node.target, str):
            name = node.target
        else:
            raise NotImplementedError(f"Unsupported assign target: {type(node.target).__name__}")

        try:
            pointer = self.scope_manager.get(name)
        except KeyError:
            raise NidavellirNameError(f"Variable '{name}' not found") from None

        store = Store(pointer=pointer, value=materialize(self.block_manager, self.id_alloc, value))
        self.block_manager.add_instruction(store)

    def visit_ReturnIR(self, node):
        value = self.lowerer.lower_expr(node.value) if node.value is not None else None

        if value is not None:
            value = materialize(self.block_manager, self.id_alloc, value)

        self.block_manager.rreturn(value)

    def visit_StmtExprIR(self, node):
        self.lowerer.lower_expr(node.expr)

    def visit_BreakIR(self, node):
        self.block_manager.break_loop()

    def visit_ContinueIR(self, node):
        self.block_manager.continue_loop()

    def visit_PassIR(self, node):
        pass

    def visit_EliminatedIR(self, node):
        pass
