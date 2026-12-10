from AST.base import ClassAST, FunctionAST
from utils.traversal import Parent, Traversal, iter_children

from .pipeline import DEFAULT_VISITORS
from .symbol_tree.builders.statements import StatementBuilder


class ASTVisitor(Traversal):
    """Traversal bound to the AST layer's processor set."""

    PROCESSORS = DEFAULT_VISITORS

    def before_run(self, nodes):
        builder = next(p for p in self.processors if isinstance(p, StatementBuilder))
        builder.on_start()

        for ast in nodes:
            self._register_functions(ast, builder)

        return nodes

    def _register_functions(self, ast, builder):
        if isinstance(ast, FunctionAST):
            builder.register_function(ast)

        entered = isinstance(ast, (FunctionAST, ClassAST))

        if entered:
            table = builder.symbol_table
            table.enter_scope()
            table.prescopes[ast.node_id] = table.current_scope

        for _, child in iter_children(ast):
            if isinstance(child, list):
                for item in child:
                    self._register_functions(item, builder)
            else:
                self._register_functions(child, builder)

        if entered:
            builder.symbol_table.exit_scope()


Visitor = ASTVisitor

__all__ = ["ASTVisitor", "Parent", "Visitor"]
