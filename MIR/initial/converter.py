from utils.walker import Walker

from ..mirs.base import ParamMIR
from ..mirs.stmts import *
from .converters import CONVERTERS
from .converters.types import TypeConverter


class MIRConverter(*CONVERTERS, Walker):
    """Recursive-descent HIR -> MIR conversion.

    Conversion handlers return MIR nodes; the walk just generates the
    MIR tree as a top-level node list. Definition nodes are indexed
    as handlers return them (``ctx["mir_index"]``), so analyzers can
    resolve forward calls without rescanning the list. Module
    assembly happens later, as a rewriter pass over the tree.
    """

    def __init__(self, ctx):
        Walker.__init__(self)

        self.ctx = ctx
        self.type_converter = TypeConverter()
        self.symbol_table = ctx["symbol_table"]
        self.index = {}
        ctx["mir_index"] = self.index

    def get_id(self, node):
        assert hasattr(node, "node_id") and node.node_id is not None, "node has no id"
        return node.node_id

    def get_symbol(self, node):
        id = self.get_id(node)
        sym = self.symbol_table.lookup_symbol_id(id)

        assert sym is not None, "symbol not found"

        return sym

    def _register(self, node):
        if isinstance(node, list):
            # BlockIR lowers to a list; its children were already
            # registered by their own lower_stmt calls in lower_suite.
            return node

        if isinstance(node, FunctionMIR):
            self.index.setdefault(node.id, node)

        elif isinstance(node, ParamMIR):
            self.index.setdefault(node.id, node)

        elif isinstance(node, DeclareMIR):
            self.index.setdefault(node.target, node)

        elif isinstance(node, ClassMIR):
            self.index.setdefault(node.id, node)

        return node

    def lower_stmt(self, node):
        # A BlockIR lowers to a list[StmtMIR]; every other statement
        # lowers to a single StmtMIR. Suites flatten lists (see below).
        return self._register(self.dispatch(node, kind="statement"))

    def lower_suite(self, nodes):
        stmts = []
        for node in nodes:
            lowered = self.lower_stmt(node)
            assert lowered is not None
            if isinstance(lowered, list):
                stmts.extend(lowered)
            else:
                stmts.append(lowered)
        return stmts

    def lower_expr(self, node):
        return self._register(self.dispatch(node, kind="expression"))

    def lower_module(self, hirs):
        return self.lower_suite(hirs)
