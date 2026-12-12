from HIR.irs import FunctionIR
from utils import RawIdAlloc
from utils.walker import Walker

from .lowerers import LOWERERS
from .lowerers.allocs import Allocator
from .mirs.module import Module
from .scopes import IdMap


class MIRLower(*LOWERERS, Walker):
    """Recursive-descent HIR -> MIR walker.

    Handlers live on the ``LOWERERS`` mixins merged in through multiple
    inheritance; this class only owns dispatch entry points, the id
    allocator, the module being built and the function-id pre-registration,
    mirroring ``LIRWalker`` minus the block machinery.
    """

    def __init__(self, ctx):
        Walker.__init__(self)

        self.ctx = ctx
        self.module = Module()
        self.id_alloc = RawIdAlloc()
        self.id_map = IdMap()
        self.allocs = Allocator(self.id_alloc, self.id_map)
        self.function_ids = {}
        self._suites = []

    @property
    def suite(self):
        """The instruction list currently being built (innermost suite)."""

        return self._suites[-1]

    def emit(self, instructions):
        """Append one instruction, or a list of them, to the current suite."""

        if isinstance(instructions, list):
            self.suite.extend(instructions)
        else:
            self.suite.append(instructions)

    def enter_scope(self, node):
        self.id_map.enter_scope()

    def exit_scope(self, node):
        self.id_map.exit_scope()

    def lower_stmt(self, node):
        return self.dispatch(node, kind="statement")

    def lower_suite(self, nodes):
        """Lower a statement sequence into a fresh suite list.

        Handlers emit into the current suite as a side effect and
        expressions return single values, so order is preserved by
        construction and nothing is collected from return values.
        """

        suite = []
        self._suites.append(suite)

        try:
            for node in nodes:
                self.lower_stmt(node)

            return suite
        finally:
            self._suites.pop()

    def lower_expr(self, node):
        return self.dispatch(node, kind="expression")

    def lower_module(self, hirs):
        # Pre-register function ids and names in the global scope first,
        # so bodies can call functions defined later in the file.
        # Processing itself follows HIR order (CollectMain puts main last).
        for hir in hirs:
            if isinstance(hir, FunctionIR):
                fn_id = self.id_alloc.alloc()
                self.function_ids[id(hir)] = fn_id
                self.allocs.define_function(self.get_name(hir), fn_id, hir.type)

        for hir in hirs:
            self.lower_stmt(hir)

        return self.module
