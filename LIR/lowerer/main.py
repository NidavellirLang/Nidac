from HIR.irs import FunctionIR
from utils import RawIdAlloc
from utils.traversal import vc_args

from ..lirs import Module
from .base import LIRLowerer
from .block_manager import BlockManager
from .scopes import ScopeManager


@vc_args(ctx=True)
class LIRLowererMain(LIRLowerer):
    __no_visitor__ = True

    def __init__(self, ctx):
        super().__init__(ctx)

        self.module = Module()
        self.id_alloc = RawIdAlloc()
        self.scope_manager = ScopeManager()
        self.block_manager = BlockManager()

        self.ctx["lir_scope_manager"] = self.scope_manager
        self.ctx["lir_module"] = self.module
        self.ctx["lir_id_alloc"] = self.id_alloc
        self.ctx["block_manager"] = self.block_manager

    def on_start(self):
        super().on_start()

        for hir in self.ctx.get("hirs", ()):
            if isinstance(hir, FunctionIR):
                self.scope_manager.add_function(hir.name, hir)

    def on_enter_scope(self, node):
        self.scope_manager.enter_scope()

        if isinstance(node, FunctionIR):
            self.block_manager.enter_block()

    def on_exit_scope(self, node):
        self.scope_manager.exit_scope()
