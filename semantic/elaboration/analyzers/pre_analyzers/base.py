from utils.errors import NidavellirTypeError

from ...symbol_tree.scope_types import scope_type_of


class PreAnalyzerBase:
    """Scope pre-opening for the pre-analysis walk.

    Registered as the first pre-processor; the walker scopes through
    this instance only, exactly once per node. Opening a scope here
    registers it in ``prescopes`` keyed by node id, so the bottom-up
    traversal re-enters the very same scope object and picks up
    everything the pre-pass recorded in it. Other pre-analyzers read
    ``symbol_table`` from ctx instead of inheriting this.
    """

    def __init__(self, ctx):
        self.ctx = ctx
        self.symbol_table = None
        self.id_alloc = None
        self._scope_stack = []

    def on_start(self):
        self.symbol_table = self.ctx["symbol_table"]
        self.id_alloc = self.ctx["id_alloc"]

    def get_id(self, ast):
        node_id = ast.node_id

        if node_id is None:
            raise NidavellirTypeError("Node id not found", ast.line)

        return node_id

    def enter_scope(self, node):
        self._scope_stack.append(node)

        table = self.symbol_table
        table.enter_scope(scope_type=scope_type_of(node))
        table.prescopes[node.node_id] = table.current_scope

    def exit_scope(self, node):
        self._scope_stack.pop()
        self.symbol_table.exit_scope()
