from utils.errors import NidavellirNameError
from utils.traversal import iter_children

from ...symbol_types import *


def _def_id(symbol):
    if symbol is None or symbol.ast_node is None:
        return None

    return symbol.ast_node.node_id


class GlobalAccessChecker:
    """Enforces the Python-style global access policy on bound symbols.

    Runs in the symbol walk after the mutation effect analyzer.
    Reading an outer definition is always allowed (no declaration
    needed). Writing through a field/index target mutates the object
    and is likewise allowed. Rebinding an outer variable is not: such
    an assignment is cast to a local declaration, severing the link
    to the outer definition (the builder normally already did this;
    this covers any assignment that slipped through bound outward).
    Decisions happen in ``finalize``, after effect propagation.
    """

    def __init__(self, ctx):
        self.ctx = ctx
        self._functions = []

    def visit_FunctionSymbol(self, node):
        self._functions.append(node)

    def visit_ClassSymbol(self, node):
        for child in node.body:
            if isinstance(child, FunctionSymbol):
                self._functions.append(child)

    def finalize(self):
        table = self.ctx["symbol_table"]

        for fn in self._functions:
            self._check_reads(fn, table)
            locals_ = self._collect_locals(fn)
            fn.body = [self._cast(stmt, locals_, table) for stmt in fn.body]

    def _check_reads(self, fn, table):
        for def_id in fn.reads:
            if table.lookup_symbol_id(def_id) is None:
                raise NidavellirNameError(
                    f"Name '{def_id}' not found",
                    fn.ast_node.line,
                )

    def _collect_locals(self, fn):
        locals_ = set()

        for arg in fn.args:
            arg_id = _def_id(arg)

            if arg_id is not None:
                locals_.add(arg_id)

        def collect(node):
            if isinstance(node, FunctionSymbol):
                locals_.add(node.ast_node.node_id)
                return

            if isinstance(node, DeclareSymbol):
                locals_.add(node.ast_node.node_id)

            for _name, child in iter_children(node):
                if isinstance(child, list):
                    for item in child:
                        collect(item)
                elif isinstance(child, dict):
                    for item in child.values():
                        collect(item)
                elif child is not None:
                    collect(child)

        for stmt in fn.body:
            collect(stmt)

        return locals_

    def _cast(self, node, locals_, table):
        if isinstance(node, FunctionSymbol):
            nested_locals = self._collect_locals(node)
            node.body = [self._cast(stmt, nested_locals, table) for stmt in node.body]
            return node

        if isinstance(node, AssignSymbol):
            declared = getattr(node, "declared", None)

            if declared is not None and _def_id(declared) not in locals_:
                declare = DeclareSymbol(
                    ast_node=node.ast_node,
                    type=node.type,
                    target=declared.target,
                    value=node.value,
                )
                table.define_symbol_id(node.ast_node.node_id, declare)

                return declare

        for name, child in iter_children(node):
            if isinstance(child, list):
                setattr(node, name, [self._cast(item, locals_, table) for item in child])
            elif isinstance(child, dict):
                setattr(
                    node,
                    name,
                    {key: self._cast(item, locals_, table) for key, item in child.items()},
                )
            elif child is not None:
                setattr(node, name, self._cast(child, locals_, table))

        return node
