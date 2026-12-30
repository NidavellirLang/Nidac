import copy

from AST.base import *
from utils.errors import *

from ....symbol_types import *
from ...helpers import v_args
from ...symbol_tree.builders.base import BaseBuilder


class BranchAnalyzer(BaseBuilder):
    targets = (IfAST,)

    def _get_declared(self, body):
        declared = set()

        for node in body or ():
            if isinstance(node, DeclareSymbol):
                declared.add(node.target.name)
            elif isinstance(node, IfSymbol):
                declared.update(merge.debug_name for merge in node.merges)

        return declared

    def _calc_declareds(self, if_dec, elif_decs, else_dec):
        branches = [if_dec, *elif_decs.values()]

        if else_dec is not None:
            branches.append(else_dec)

        available = branches[0].copy()
        all_names = branches[0].copy()

        for declared in branches[1:]:
            available.intersection_update(declared)
            all_names.update(declared)

        return available, all_names - available

    def _create_merged(self, node, name):
        ast_node = copy.copy(node)
        ast_node.node_id = self.id_alloc.alloc()

        merged = DeclareSymbol(
            ast_node=ast_node,
            target=IdentifierSymbol(ast_node=ast_node, name=name),
            value=None,
        )
        self.symbol_table.define_symbol_id(ast_node.node_id, merged)

        enclosing = self.symbol_table.current_scope.parent
        if enclosing is not None:
            enclosing.define_assignment(name, merged)

        return merged

    def visit_IfAST(self, node: IfAST):
        if_sym = self.get_lk(node)
        assert if_sym is not None

        available, unavailable = self._calc_declareds(
            self._get_declared(if_sym.body),
            {elf.node_id: self._get_declared(elf.body) for elf in if_sym.elifs},
            self._get_declared(if_sym.elses.body) if if_sym.elses is not None else None,
        )

        enclosing = self.symbol_table.current_scope.parent

        if enclosing is not None:
            for name in unavailable:
                existing = enclosing.registry.norm_assignments.get(name)

                if existing is None or isinstance(existing, UnavailableSymbol):
                    enclosing.registry.norm_assignments[name] = UnavailableSymbol(
                        ast_node=node,
                        why=(
                            f"Variable '{name}' is not defined in all branches "
                            "and cannot be used here"
                        ),
                    )

        for name in available:
            merged = self._create_merged(node, name)

            merge_ast = copy.copy(node)
            merge_ast.node_id = self.id_alloc.alloc()

            merge_sym = AssignSymbol(
                ast_node=merge_ast,
                target=VariableSymbol(
                    ast_node=merge_ast,
                    name=name,
                    lookup=merged,
                ),
                value=None,
                declared=merged,
            )
            self.symbol_table.define_symbol_id(merge_ast.node_id, merge_sym)

            merger_ast = copy.copy(node)
            merger_ast.node_id = self.id_alloc.alloc()

            merger = MergeAssignmentSymbol(
                ast_node=merger_ast,
                merge_sym=merge_sym,
                debug_name=name,
            )
            self.symbol_table.define_symbol_id(merger_ast.node_id, merger)

            if_sym.merges.append(merger)
