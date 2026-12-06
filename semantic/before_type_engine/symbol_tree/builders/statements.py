from AST.base import *
from utils.errors import *
from .base import BaseBuilder
from ...helpers import *
from ....symbol_types import *


class StatementBuilder(BaseBuilder):
    __only_namespace__ = True
    targets = (StmtAST,)

    def on_enter_scope(self, ast):
        self.symbol_table.enter_scope()

    def on_exit_scope(self, ast):
        self.symbol_table.exit_scope()

    def get_parent_assign(self, ast):
        if not isinstance(ast.target, IdentifierAST):
            return None

        return self.symbol_table.lookup_assignment_name(ast.target.name)

    @v_args(childs=True, derived_data=True)
    def visit_FunctionAST(self, ast, childs=None, derived=None):
        name = ast.name.name
        return_type = ast.type

        symbol = self.create(FunctionSymbol, ast, type=return_type, **childs)

        for returned in derived.returned:
            symbol.returned.append(returned)

        self.symbol_table.define_func_name(name, symbol)
        return symbol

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
        symbol = self.create(DeclareSymbol, node, value=None, **childs)
        self.symbol_table.define_assignment_name(name, symbol)
        return symbol

    @v_args(childs=True)
    def visit_AssignAST(self, node, childs=None):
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
            declared.uses.append(symbol)

        return symbol

    @v_args(childs=True)
    def visit_WhileAST(self, node, childs=None):
        symbol = self.create(WhileSymbol, node, **childs)
        return symbol
