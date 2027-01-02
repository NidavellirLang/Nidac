from AST.base import *
from language.magics import MagicKind
from utils.errors import *
from .base import BaseBuilder
from ...helpers import *
from ..scope_types import scope_type_of
from ....symbol_types import *


class StatementBuilder(BaseBuilder):
    namespace = BaseBuilder
    targets = (StmtAST,)

    def on_enter_scope(self, ast):
        self.symbol_table.enter_scope(
            scope_type=scope_type_of(ast), node_id=self.get_id(ast)
        )

    def on_exit_scope(self, ast):
        self.symbol_table.exit_scope()

    def get_parent_assign(self, ast):
        if not isinstance(ast.target, IdentifierAST):
            raise

        name = ast.target.name
        if (
            self.symbol_table.has_global_reference(name)
            and not self.symbol_table.has_global_scope()
        ):
            return self.symbol_table.lookup_assignment_name_global(name)

        return self.symbol_table.lookup_write_name(name)

    @v_args(childs=True, derived_data=True)
    def visit_FunctionAST(self, ast, childs=None, derived=None):
        symbol = self.symbol_table.lookup_symbol_id(self.get_id(ast))
        symbol.name = childs.name
        symbol.args = childs.args
        symbol.body = childs.body

        for returned in derived.returned:
            symbol.returned.append(returned)

        self._apply_captures(symbol)

        return symbol

    def _apply_captures(self, fn_symbol):
        """Stamp pre-walk captures onto this function's declarations.

        Called from ``visit_FunctionAST`` after the body is built.
        By then the prescope has been popped, but the scope object
        itself is still the current traversal scope for this
        function (exit happens after the handler returns, via the
        traversal's scope bracket). The capturing function's own
        record is filled from the analyzer's collected captures.
        """

        scope = self.symbol_table.current_scope

        if scope is not None and scope is not self.symbol_table.global_scope:
            for stmt in fn_symbol.body:
                if isinstance(stmt, DeclareSymbol) and scope.is_captured(
                    stmt.target.name
                ):
                    stmt.captured = True

        analyzer = self.ctx.get("capture_analyzer")

        if analyzer is not None:
            analyzer.apply_captures(fn_symbol)

    def visit_GlobalAccessAST(self, ast):
        names = []
        for target in ast.targets:
            res = self.symbol_table.lookup_assignment_name_global(target.name)
            if res is None:
                raise NidavellirNameError(
                    f"Global variable '{target.name}' not found", ast.line
                )

            self.symbol_table.declare_global(target.name)
            names.append(target.name)

        return self.create(GlobalAccessSymbol, ast, names=names)

    def visit_PassAST(self, ast):
        return self.create(PassSymbol, ast)

    @v_args(childs=True, derived_data=True)
    def visit_ReturnAST(self, ast, childs, derived=None):
        symbol = self.create(ReturnSymbol, ast, **childs)
        derived.accumulate("returned", symbol)

        return symbol

    @v_args(childs=True)
    def visit_StorageDeclarationAST(self, node, childs=None):
        name = node.target.name
        symbol = self.create(DeclareSymbol, node, type=node.type, value=None, **childs)
        self.symbol_table.define_assignment_name(name, symbol)
        return symbol

    def _create_assignment(self, node, childs, parent_assign):
        if parent_assign is not None:
            symbol_type = (
                GlobalAssignSymbol
                if isinstance(parent_assign, GlobalDeclareSymbol)
                else AssignSymbol
            )
            return self.create(symbol_type, node, declared=parent_assign, **childs)

        name = node.target.name

        if self.symbol_table.has_global_access(name):
            if not self.symbol_table.has_global_scope():
                raise NidavellirSemanticError(
                    f"Global variable '{name}' not found", node.line
                )
            # Only an explicit `global` declaration in this function
            # turns a top-level assignment into a global declare.
            # The name must be declared in the current function scope.
            if self.symbol_table.declares_global(name):
                return self.create(GlobalDeclareSymbol, node, type=node.type, **childs)

        return self.create(DeclareSymbol, node, type=node.type, **childs)

    @v_args(childs=True)
    def visit_AssignAST(self, node, childs=None):
        if isinstance(node.target, FieldAccessAST):
            return self.create(AssignSymbol, node, declared=None, **childs)

        declared = self.get_parent_assign(node)
        symbol = self._create_assignment(node, childs, declared)

        if declared is None:
            self.symbol_table.define_assignment_name(node.target.name, symbol)

        return symbol

    @v_args(childs=True)
    def visit_WhileAST(self, node, childs=None):
        symbol = self.create(WhileSymbol, node, **childs)
        return symbol

    def _calculate_class_field(self, body):
        methods = {}
        fields = {}
        magics = {}

        for node in body:
            kind = None

            if isinstance(node, FunctionSymbol):
                name = node.name.name
                kind = MagicKind.find(name)

                table = magics if kind is not None else methods
                key = kind if kind is not None else name
            elif isinstance(node, DeclareSymbol):
                name = node.target.name
                table = fields
                key = name
            else:
                continue

            if (
                name in methods
                or name in fields
                or (kind is not None and kind in magics)
            ):
                raise NidavellirSemanticError(
                    f"Member '{name}' is already defined in this class",
                    node.ast_node.line,
                )

            table[key] = node

        return methods, fields, magics

    @v_args(childs=True)
    def visit_ClassAST(self, node, childs=None):
        methods, fields, magics = self._calculate_class_field(childs.body)

        symbol = self.create(
            ClassSymbol,
            node,
            name=childs.name,
            body=childs.body,
            methods=methods,
            fields=fields,
            magics=magics,
        )

        self.symbol_table.define_class_in_parent(childs.name.name, node.node_id, symbol)

        return symbol

    @v_args(childs=True)
    def visit_ElseAST(self, node, childs):
        return self.create(ElseSymbol, node, **childs)

    @v_args(childs=True)
    def visit_ElifAST(self, node, childs):
        return self.create(ElifSymbol, node, **childs)

    @v_args(childs=True)
    def visit_IfAST(self, node, childs):
        return self.create(IfSymbol, node, **childs)
