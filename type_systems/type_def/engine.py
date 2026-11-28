"""Automatic type definition engine.

Drives the symbol-tree traversal through :class:`TypeTraversal`. The inference
rules themselves live in :mod:`.processors`; this module only wires the engine
to the traversal and keeps the historical ``process``/``run`` entry points.
"""

import sys

from .type_visitor import TypeTraversal


class AutoTypeDefEngine:
    def __init__(self, sym_tree, ctx=None):
        self.sym_tree = sym_tree
        self.ctx = ctx

        self.traversal = TypeTraversal(ctx=ctx)

    # ------------------------------------------------------------------
    # Running
    # ------------------------------------------------------------------

    def run(self):
        sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))
        self.traversal.run(self.sym_tree)

    def process(self, sym):
        """Walk a single symbol on demand."""

        return self.traversal.walk(sym)

    def process_from_list(self, syms):
        for sym in syms:
            self.process(sym)
