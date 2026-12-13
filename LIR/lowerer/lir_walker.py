from HIR.irs import ClassIR, FunctionIR
from utils import RawIdAlloc
from utils.walker import Walker

from ..lirs import ModuleLIR
from .block_manager import BlockManager
from .classes import Classes
from .expressions import Expressions
from .statements import Statements


class LIRWalker(Walker):
    """Walks the HIR tree top-down and dispatches each node to a
    ``visit_<Name>`` method on ``Statements`` / ``Expressions`` / ``Classes``
    (or here for suites). No lowering logic lives here."""

    def __init__(self, ctx):
        super().__init__()

        self.ctx = ctx
        self.module = ModuleLIR()
        self.id_alloc = RawIdAlloc()
        self.block_manager = BlockManager(self.id_alloc)
        self.function_ids = {}

        self.statements = Statements(self)
        self.expressions = Expressions(self)
        self.classes = Classes(self)

        ctx["lir_module"] = self.module
        ctx["lir_id_alloc"] = self.id_alloc
        ctx["block_manager"] = self.block_manager

    # ------------------------------ dispatch ------------------------------

    def _targets(self):
        return (self.statements, self.expressions, self.classes, self)

    def lower_stmt(self, node):
        return self.dispatch(node, kind="statement")

    def lower_expr(self, node):
        return self.dispatch(node, kind="expression")

    # ------------------------------ walking ------------------------------

    def lower_module(self, hirs):
        for hir in hirs:
            if isinstance(hir, FunctionIR):
                self.function_ids[id(hir)] = self.id_alloc.alloc()

        for hir in hirs:
            if isinstance(hir, (FunctionIR, ClassIR)):
                self.lower_stmt(hir)

        return self.module

    def lower_suite(self, stmts):
        for stmt in stmts:
            if stmt is None:
                continue

            self.block_manager.ensure_open_block()
            self.lower_stmt(stmt)

    def visit_BlockIR(self, node):
        self.lower_suite(node.body)

        return None
