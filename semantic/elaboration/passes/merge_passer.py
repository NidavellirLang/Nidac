from utils.rewriter import Rewriter
from utils import VisitDispatcher
from utils.traversal import iter_children

from ...symbol_types import *


class MergePasser(VisitDispatcher, Rewriter):
    targets = (IfSymbol,)
    statement_types = (Symbol,)

    def __post_init__(self, *a):
        self._symbol_table = self.ctx.get("symbol_table")

    def _iter_symbols(self, node):
        yield node

        for _name, child in iter_children(node):
            if isinstance(child, list):
                for item in child:
                    yield from self._iter_symbols(item)
            elif isinstance(child, dict):
                for item in child.values():
                    yield from self._iter_symbols(item)
            elif child is not None:
                yield from self._iter_symbols(child)

    def _walk_list(self, body):
        for stmt in body or ():
            yield from self._iter_symbols(stmt)

    def _collect_olds(self, branches, name):
        olds = []

        for body in branches:
            for stmt in body:
                if isinstance(stmt, DeclareSymbol) and stmt.target.name == name:
                    olds.append(stmt)

            for sym in self._walk_list(body):
                if isinstance(sym, IfSymbol):
                    for merge in sym.merges:
                        declared = merge.merge_sym.declared if merge.merge_sym else None

                        if (
                            isinstance(declared, DeclareSymbol)
                            and declared.target.name == name
                            and all(declared is not old for old in olds)
                        ):
                            olds.append(declared)

        return olds

    def _rewire(self, node, name, merged):
        branches = [node.body]
        branches.extend(elf.body for elf in node.elifs)

        if node.elses is not None:
            branches.append(node.elses.body)

        olds = self._collect_olds(branches, name)

        for body in branches:
            for index, stmt in enumerate(body):
                if isinstance(stmt, DeclareSymbol) and stmt.target.name == name:
                    replacement = AssignSymbol(
                        ast_node=stmt.ast_node,
                        target=VariableSymbol(
                            ast_node=stmt.ast_node, name=name, lookup=merged
                        ),
                        value=stmt.value,
                        declared=merged,
                    )
                    body[index] = replacement

                    if self._symbol_table is not None and stmt.node_id is not None:
                        self._symbol_table.define_symbol_id(
                            stmt.node_id, replacement
                        )

        for body in branches:
            for sym in self._walk_list(body):
                if isinstance(sym, VariableSymbol) and any(
                    sym.lookup is old for old in olds
                ):
                    sym.lookup = merged

                if isinstance(sym, AssignSymbol) and any(
                    sym.declared is old for old in olds
                ):
                    sym.declared = merged

    def visit_IfSymbol(self, node):
        for merge in node.merges:
            merged = merge.merge_sym.declared

            if merged is not None:
                self._rewire(node, merge.debug_name, merged)

        return node
