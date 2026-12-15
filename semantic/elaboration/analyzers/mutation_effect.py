from utils.traversal import iter_children

from ...symbol_types import *


def _def_id(symbol):
    """Identity of a definition symbol: its AST node's id."""

    if symbol is None or symbol.ast_node is None:
        return None

    return symbol.ast_node.node_id


def _root_variable(target):
    while isinstance(target, (FieldAccessSymbol, IndexAccessSymbol)):
        target = target.target

    return target if isinstance(target, VariableSymbol) else None


class MutationEffectAnalyzer:
    """Computes per-function read/write effects over outside definitions.

    Runs as a symbol-tree walker after elaboration/binding: each
    ``FunctionSymbol`` (including methods and nested functions) gets
    ``reads``/``writes`` sets of definition ids it touches outside its
    own frame. Direct call edges to known functions are collected and
    propagated to a fixpoint in :meth:`finalize`; unknown callees are
    recorded but contribute nothing yet (conservative handling lands
    with the check stage).
    """

    def __init__(self, ctx):
        self.ctx = ctx
        self._direct = {}

    # -- entry points (MultiWalker dispatch) -------------------------

    def visit_FunctionSymbol(self, node):
        self._run_function(node)

    def visit_ClassSymbol(self, node):
        for child in node.body:
            if isinstance(child, FunctionSymbol):
                self._run_function(child)

    # -- per-function walk -------------------------------------------

    def _run_function(self, fn):
        frame = {
            "reads": set(),
            "writes": set(),
            "locals": set(),
            "calls": set(),
            "unknown": False,
        }

        for arg in fn.args:
            arg_id = _def_id(arg)

            if arg_id is not None:
                frame["locals"].add(arg_id)

        for stmt in fn.body:
            self._walk(stmt, frame)

        fn.reads = frame["reads"] - frame["locals"]
        fn.writes = frame["writes"] - frame["locals"]
        self._direct[fn.ast_node.node_id] = (fn, frame["calls"], frame["unknown"])

    def _walk(self, node, frame):
        if isinstance(node, FunctionSymbol):
            frame["locals"].add(node.ast_node.node_id)
            self._run_function(node)
            return

        if isinstance(node, DeclareSymbol):
            frame["locals"].add(node.ast_node.node_id)
            self._walk_children(node, frame)
            return

        if isinstance(node, AssignSymbol):
            self._record_assign(node, frame)
            self._walk_children(node, frame, skip=("target",))
            self._walk_target(node.target, frame)
            return

        if isinstance(node, VariableSymbol):
            lookup = node.lookup

            if isinstance(lookup, DeclareSymbol):
                frame["reads"].add(_def_id(lookup))

            return

        if isinstance(node, CallSymbol):
            self._record_call(node, frame)

        self._walk_children(node, frame)

    def _record_assign(self, node, frame):
        if isinstance(node.target, VariableSymbol):
            declared = getattr(node, "declared", None)

            if declared is not None:
                frame["writes"].add(_def_id(declared))

            return

        root = _root_variable(node.target)

        if root is not None and isinstance(root.lookup, DeclareSymbol):
            frame["writes"].add(_def_id(root.lookup))

    def _record_call(self, node, frame):
        if isinstance(node.lookup, FunctionSymbol):
            frame["calls"].add(node.lookup.ast_node.node_id)
        elif node.lookup is not None:
            frame["unknown"] = True

    def _walk_target(self, target, frame):
        """Walk an assignment target subtree without read-recording its root."""

        if isinstance(target, FieldAccessSymbol):
            self._walk_target(target.target, frame)
            return

        if isinstance(target, IndexAccessSymbol):
            self._walk_target(target.target, frame)
            self._walk(target.index, frame)
            return

        if isinstance(target, VariableSymbol):
            return

        self._walk(target, frame)

    def _walk_children(self, node, frame, skip=()):
        for name, child in iter_children(node):
            if name in skip:
                continue

            if isinstance(child, list):
                for item in child:
                    self._walk(item, frame)
            elif isinstance(child, dict):
                for item in child.values():
                    self._walk(item, frame)
            elif child is not None:
                self._walk(child, frame)

    # -- interprocedural propagation ---------------------------------

    def finalize(self):
        changed = True

        while changed:
            changed = False

            for fn, calls, _unknown in self._direct.values():
                for callee_id in calls:
                    callee_entry = self._direct.get(callee_id)

                    if callee_entry is None:
                        continue

                    callee = callee_entry[0]

                    for target, source in (
                        (fn.reads, callee.reads),
                        (fn.writes, callee.writes),
                    ):
                        before = len(target)
                        target |= source
                        changed = changed or len(target) != before
