from .base import LIRLowerer, Module
from utils.traversal import vc_args
from utils import RawIdAlloc
from .scopes import ScopeManager
from .basic_block import BlockManager


@vc_args(ctx=True)
class LIRLowererMain(LIRLowerer):
    def __init__(self, ctx):
        self.module = Module()
        self.ctx = ctx
        self.id_alloc = RawIdAlloc()
        self.scope_manager = ScopeManager()
        self.block_manager = BlockManager()

        self.ctx["lir_scope_manager"] = self.scope_manager
        self.ctx["lir_module"] = self.module
        self.ctx["lir_id_alloc"] = self.id_alloc
        self.ctx["block_manager"] = self.block_manager

    def on_enter_scope(self, _):
        print("ENTER: ", type(_))
        self.scope_manager.enter_scope()

        self.block_manager.enter_block()

    def on_exit_scope(self, node):
        print("exit: ", type(node))
        self.scope_manager.exit_scope()

    def visit(self, node):
        pass
