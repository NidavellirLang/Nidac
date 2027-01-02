from .analyses import AnalyzeWalkers, ISOLATED_ANALYZERS
from .symbol_visitor import TypeDef


class TypeSystem:
    def __init__(self, symbol_tree, ctx=None, dump_source=False):
        self.symbol_tree = symbol_tree
        self.ctx = ctx if ctx is not None else {}
        self.dump_source = dump_source
        self.type_def()

        self.dump_type_source()

    def dump_type_source(self):
        if self.dump_source:
            print("===== SYMBOL TREE =====")
            print("\n".join(str(node) for node in self.symbol_tree))

    def type_def(self):
        self.tdv = TypeDef(self.ctx)
        self.tdv.run(self.symbol_tree)
        self.analyze()

    def analyze(self):
        self.ctx["type_roots"] = self.symbol_tree

        runner = AnalyzeWalkers(self.ctx)

        self.ctx["type_analyze_result"] = runner.run_analyze(
            [], ISOLATED_ANALYZERS, self.symbol_tree, {}
        )
