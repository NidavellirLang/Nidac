from functools import lru_cache

from HIR.irs import ClassIR, FunctionIR
from utils import RawIdAlloc

from ..lirs import Module
from .block_manager import BlockManager
from .classes import Classes
from .expressions import Expressions
from .scopes import ScopeManager
from .statements import Statements


class LIRWalker:
    """Walks the HIR tree top-down and dispatches each node to a
    ``visit_<Name>`` method on ``Statements`` / ``Expressions`` / ``Classes``
    (or here for suites). No lowering logic lives here. Handler resolution is
    memoized per node type: same node -> same ``(handler, scoped)``."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.module = Module()
        self.id_alloc = RawIdAlloc()
        self.scope_manager = ScopeManager()
        self.block_manager = BlockManager(self.id_alloc)
        self.function_ids = {}

        self.statements = Statements(self)
        self.expressions = Expressions(self)
        self.classes = Classes(self)

        # Per-instance cache: bound handlers die with this walker.
        self._resolve = lru_cache(maxsize=None)(self._resolve)

        ctx["lir_scope_manager"] = self.scope_manager
        ctx["lir_module"] = self.module
        ctx["lir_id_alloc"] = self.id_alloc
        ctx["block_manager"] = self.block_manager

    # ------------------------------ dispatch ------------------------------

    def _resolve(self, node_type):
        name = f"visit_{node_type.__name__}"

        for target in (self.statements, self.expressions, self.classes, self):
            handler = getattr(target, name, None)

            if handler is not None:
                return handler, getattr(node_type, "__scope__", False)

        return None, False

    def lower_stmt(self, node):
        handler, scoped = self._resolve(type(node))

        if handler is None:
            raise NotImplementedError(f"Unsupported statement: {type(node).__name__}")

        if scoped:
            self.scope_manager.enter_scope()

            try:
                return handler(node)
            finally:
                self.scope_manager.exit_scope()

        return handler(node)

    def lower_expr(self, node):
        handler, scoped = self._resolve(type(node))

        if handler is None:
            raise NotImplementedError(f"Unsupported expression: {type(node).__name__}")

        if scoped:
            self.scope_manager.enter_scope()

            try:
                return handler(node)
            finally:
                self.scope_manager.exit_scope()

        return handler(node)

    # ------------------------------ walking ------------------------------

    def lower_module(self, hirs):
        for hir in hirs:
            if isinstance(hir, FunctionIR):
                self.scope_manager.add_function(hir.name, hir)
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
