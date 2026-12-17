from AST.base import *
from utils.errors import *
from utils.traversal import iter_children

from ....symbol_types import DeclareSymbol


def _frame_decls(node):
    """name -> decl node_id map for one function's own frame."""

    decls = {}

    for arg in node.args:
        if isinstance(arg, StorageDeclarationAST):
            decls[arg.target.name] = arg.node_id

    def collect(statement):
        if isinstance(statement, FunctionAST):
            return

        if isinstance(statement, DefinitionAST):
            decls[statement.target.name] = statement.node_id

        if isinstance(statement, AssignAST) and isinstance(
            statement.target, IdentifierAST
        ):
            decls.setdefault(statement.target.name, statement.node_id)

        for _child_name, child in iter_children(statement):
            if isinstance(child, list):
                for item in child:
                    collect(item)
            elif isinstance(child, dict):
                for item in child.values():
                    collect(item)
            elif child is not None:
                collect(child)

    for statement in node.body:
        collect(statement)

    return decls


class CaptureAnalyzer:

    def __init__(self, ctx):
        self.ctx = ctx
        self.symbol_table = None
        self._frames = []
        self._captured_decls = {}
        self._captures_by_fn = {}

    def on_start(self):
        self.symbol_table = self.ctx["symbol_table"]
        self._frames = []
        self._captured_decls = {}
        self._captures_by_fn = {}

    def apply_captures(self, fn_symbol):
        for stmt in fn_symbol.body:
            if isinstance(stmt, DeclareSymbol) and stmt.node_id in self._captured_decls:
                stmt.captured = True

        fn_symbol.captures[:] = list(self._captures_by_fn.get(fn_symbol.node_id, ()))

    def visit_FunctionAST(self, node):
        self._frames.append((node, _frame_decls(node)))

    def exit_scope(self, node):
        if self._frames and self._frames[-1][0] is node:
            self._frames.pop()

    def visit_VariableAST(self, node):
        if not self._frames:
            return

        if node.name in self._frames[-1][1]:
            return

        for fn_node, decls in reversed(self._frames[:-1]):
            if node.name in decls:
                self._prescope_of(fn_node).capture(node.name)
                decl_id = decls[node.name]
                self._captured_decls[decl_id] = True
                capturing = self._frames[-1][0]
                captures = self._captures_by_fn.setdefault(capturing.node_id, [])

                if decl_id not in captures:
                    captures.append(decl_id)

                return

    def _prescope_of(self, fn_node):
        prescope = self.symbol_table.prescopes.get(fn_node.node_id)

        if prescope is None:
            symbol = self.symbol_table.lookup_symbol_id(fn_node.node_id)
            prescope = getattr(symbol, "scope", None)

        if prescope is None:
            raise NidavellirInternalError("capture target function has no prescope")

        return prescope
