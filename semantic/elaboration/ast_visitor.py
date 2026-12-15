from AST.base import ClassAST, FunctionAST
from utils.traversal import Parent, Traversal, iter_children
from utils.walker import MultiWalker

from .pipeline import AST_DEFAULT_BOTTOM_UP_VISITORS, SYMBOL_DEFAULT_WALKERS
from .symbol_tree.scope_types import scope_type_of
from .symbol_tree.builders.statements import StatementBuilder


class ASTBottomUpVisitor(Traversal):
    """Traversal bound to the AST layer's processor set."""

    PROCESSORS = AST_DEFAULT_BOTTOM_UP_VISITORS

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
            table.enter_scope(scope_type=scope_type_of(ast))
            table.prescopes[ast.node_id] = table.current_scope

        for _, child in iter_children(ast):
            if isinstance(child, list):
                for item in child:
                    self._register_functions(item, builder)
            else:
                self._register_functions(child, builder)

        if entered:
            builder.symbol_table.exit_scope()


class SymbolWalkVisitor(MultiWalker):
    PROCESSORS = SYMBOL_DEFAULT_WALKERS

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx

        self.processor_instances = tuple(cls(ctx) for cls in self.PROCESSORS)

    def _targets(self):
        return self.processor_instances

    def run(self, symbols):
        for sym in symbols:
            self.dispatch(node=sym, kind="Semantic symbol visitors", optional=True)

        for target in self.processor_instances:
            finalize = getattr(target, "finalize", None)

            if callable(finalize):
                finalize()


class Visitor:
    def __init__(self, ctx):
        self.ast_bottom_up = ASTBottomUpVisitor(ctx)
        self.symbol_walk = SymbolWalkVisitor(ctx)

    def run(self, ast):
        symbol_table, symbol_tree = self.ast_bottom_up.run(ast)
        self.symbol_walk.run(symbol_tree)

        return symbol_table, symbol_tree


__all__ = ["Parent", "Visitor"]
