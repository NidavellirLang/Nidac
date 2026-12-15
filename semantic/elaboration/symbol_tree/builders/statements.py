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

    def register_function(self, ast):
        if (symbol := self.symbol_table.lookup_symbol_id(self.get_id(ast))) is not None:
            return symbol

        symbol = self.create(FunctionSymbol, ast, type=ast.type, name=None)
        self.symbol_table.define_func_name(ast.name.name, symbol)

        return symbol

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
        if self.symbol_table.is_global(name):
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

        return symbol

    def visit_GlobalAccessAST(self, ast):
        names = []
        for target in ast.targets:
            res = self.symbol_table.lookup_assignment_name_global(target.name)
            if res is None:
                raise NidavellirNameError(
                    f"Global variable '{target.name}' not found", ast.line
                )

            self.symbol_table.define_global_access(target.name)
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

    @v_args(childs=True)
    def visit_AssignAST(self, node, childs=None):
        if isinstance(node.target, FieldAccessAST):
            symbol = self.create(AssignSymbol, node, declared=None, **childs)
            return symbol

        declared = self.get_parent_assign(node)

        declared_type = declared.type if declared is not None else node.type

        if declared is None:
            symbol = self.create(DeclareSymbol, node, type=declared_type, **childs)
            self.symbol_table.define_assignment_name(
                node.target.name,
                symbol,
            )
        else:
            symbol = self.create(
                AssignSymbol, node, type=declared_type, declared=declared, **childs
            )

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
