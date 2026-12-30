from .symbol_tree.symbol_table import SymbolTableManager

from utils.traversal import Parent, Traversal, iter_children
from utils.walker import MultiWalker

from .pipeline import DEFAULT_PRE, DEFAULT_TRAVERSAL, DEFAULT_POST
from .passes.merge_passer import MergePasser
from .symbol_tree.builders.statements import StatementBuilder


class ASTWalkVisitor(MultiWalker):
    PROCESSORS = DEFAULT_PRE

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx

        self.processor_instances = tuple(cls(ctx) for cls in self.PROCESSORS)

    def _targets(self):
        return self.processor_instances

    def on_dispatch_end(self, node, kind="node", optional=False):
        """Descend into ``node``'s children after its handlers have run."""

        if getattr(type(node), "__iter_child__", True) is False:
            return

        for _name, child in iter_children(node):
            if isinstance(child, list):
                for item in child:
                    self.dispatch(item, kind=kind, optional=optional)
            elif isinstance(child, dict):
                for item in child.values():
                    self.dispatch(item, kind=kind, optional=optional)
            elif child is not None:
                self.dispatch(child, kind=kind, optional=optional)

    def enter_scope(self, node):
        self.processor_instances[0].enter_scope(node)

    def exit_scope(self, node):
        for target in self.processor_instances:
            exit_ = getattr(target, "exit_scope", None)

            if callable(exit_):
                exit_(node)

    def run(self, symbols):
        for target in self.processor_instances:
            on_start = getattr(target, "on_start", None)

            if callable(on_start):
                on_start()

        from .analyzers.pre_analyzers.capture_effects import CaptureAnalyzer

        for target in self.processor_instances:
            if isinstance(target, CaptureAnalyzer):
                self.ctx["capture_analyzer"] = target
                break

        for sym in symbols:
            self.dispatch(node=sym, kind="Semantic symbol visitors", optional=True)

        for target in self.processor_instances:
            finalize = getattr(target, "finalize", None)

            if callable(finalize):
                finalize()


class ASTBottomUpVisitor(Traversal):
    """Traversal bound to the AST layer's processor set."""

    PROCESSORS = DEFAULT_TRAVERSAL

    def before_run(self, nodes):
        builder = next(p for p in self.processors if isinstance(p, StatementBuilder))
        builder.on_start()

        return nodes


class SymbolWalkVisitor(MultiWalker):
    PROCESSORS = DEFAULT_POST

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx

        self.processor_instances = tuple(cls(ctx) for cls in self.PROCESSORS)

    def _targets(self):
        return self.processor_instances

    def on_dispatch_end(self, node, kind="node", optional=False):
        if getattr(type(node), "__iter_child__", True) is False:
            return

        for _name, child in iter_children(node):
            if isinstance(child, list):
                for item in child:
                    self.dispatch(item, kind=kind, optional=optional)
            elif isinstance(child, dict):
                for item in child.values():
                    self.dispatch(item, kind=kind, optional=optional)
            elif child is not None:
                self.dispatch(child, kind=kind, optional=optional)

    def run(self, symbols):
        for sym in symbols:
            self.dispatch(node=sym, kind="Semantic symbol visitors", optional=True)

        for target in self.processor_instances:
            finalize = getattr(target, "finalize", None)

            if callable(finalize):
                finalize()


class Visitor:
    def __init__(self, ctx):
        self.ctx = ctx
        self.symbol_table = SymbolTableManager()
        ctx["symbol_table"] = self.symbol_table

        self.pre = ASTWalkVisitor(ctx)
        self.traversal = ASTBottomUpVisitor(ctx)
        self.passer = MergePasser()
        self.post = SymbolWalkVisitor(ctx)

    def run(self, ast):
        self.pre.run(ast)
        symbol_tree = self.traversal.run(ast)
        symbol_tree = self.passer.run(symbol_tree, self.ctx)
        self.post.run(symbol_tree)

        return self.symbol_table, symbol_tree


__all__ = ["Parent", "Visitor"]
