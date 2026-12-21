from language.intrinsics import IntrinsicRegistry
from utils.errors import *
from AST.base import *
from ..helpers import vc_args
from ...symbol_types import *


@vc_args(ctx=True)
class NameChecker:
    targets = (FunctionAST, AssignAST, ClassAST)

    def __init__(self, ctx):
        self.ctx = ctx
        self.symbol_table = None
        self.resolved_names = IntrinsicRegistry

    def on_start(self):
        self.symbol_table = self.ctx["symbol_table"]

    def _check_name(self, name, node, categories, category):
        if name in self.resolved_names:
            raise NidavellirSemanticError(
                f"{category} '{name}' conflicts with a reserved intrinsic name",
                node.line,
            )

        registry = self.symbol_table.current_scope.registry

        for table_name in categories:
            current = getattr(registry, table_name).get(name)

            if current is None or isinstance(current, UnavailableSymbol):
                continue

            if current.ast_node is node:
                return

            raise NidavellirSemanticError(
                f"{category} '{name}' already exists in scope "
                "and cannot be redefined",
                lines=[current.ast_node.line, node.line],
            )

    def visit_AssignAST(self, node):
        if not isinstance(node.target, IdentifierAST):
            return

        self._check_name(
            node.target.name,
            node,
            ("norm_functions", "norm_classes"),
            "Assignment",
        )

    def visit_FunctionAST(self, node):
        self._check_name(
            node.name.name,
            node,
            ("norm_assignments", "norm_functions", "norm_classes"),
            "Function",
        )

    def visit_ClassAST(self, node):
        self._check_name(
            node.name.name,
            node,
            ("norm_assignments", "norm_functions", "norm_classes"),
            "Class",
        )
