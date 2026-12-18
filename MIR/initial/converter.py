from utils.walker import Walker

from .converters import CONVERTERS


class MIRConverter(*CONVERTERS, Walker):
    """Recursive-descent HIR -> MIR conversion.

    Conversion handlers return MIR nodes; the walk just generates the
    MIR tree. Module assembly happens later, as a rewriter pass over
    the tree.
    """

    def __init__(self, ctx):
        Walker.__init__(self)

        self.ctx = ctx
        self.symbol_table = ctx["symbol_table"]

    def get_id(self, node):
        assert hasattr(node, "node_id") and node.node_id is not None, "node has no id"
        return node.node_id

    def get_symbol(self, node):
        id = self.get_id(node)
        sym = self.symbol_table.lookup_symbol_id(id)

        assert sym is not None, "symbol not found"

        return sym

    def lower_stmt(self, node):
        return self.dispatch(node, kind="statement")

    def lower_suite(self, nodes):
        return [self.lower_stmt(node) for node in nodes]

    def lower_expr(self, node):
        return self.dispatch(node, kind="expression")

    def lower_module(self, hirs):
        return [self.lower_stmt(hir) for hir in hirs]
