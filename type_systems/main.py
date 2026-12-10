from utils import SysArgs
from .range_analysis import RangeAnalyzer
from .symbol_visitor import TypeDef


class TypeSystem:
    def __init__(self, symbol_tree, ctx=None, optimization=False, dump_source=False):
        self.symbol_tree = symbol_tree
        self.ctx = ctx
        self.dump_source = dump_source
        self.type_def()

        if optimization:
            self.optimize()

        self.dump_type_source()

    def dump_type_source(self):
        if self.dump_source:
            print("===== SYMBOL TREE =====")
            print("\n".join(str(node) for node in self.symbol_tree))

    def type_def(self):
        self.tdv = TypeDef(self.ctx)
        self.tdv.run(self.symbol_tree)

    def optimize(self):
        RangeAnalyzer(self.symbol_tree).run()
