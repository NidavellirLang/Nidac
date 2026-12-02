from .type_def import AutoTypeDefEngine
from utils import SysArgs


class TypeSystem:
    def __init__(self, symbol_tree, ctx=None, optimization=False):
        self.symbol_tree = symbol_tree
        self.ctx = ctx

        self.type_def()

        if optimization:
            self.optimize()

    def type_def(self):
        self.tde = AutoTypeDefEngine(self.symbol_tree, ctx=self.ctx)
        self.tde.run()

        if SysArgs.dump_type_engine:
            print("===== SYMBOL TREE =====")
            print("\n".join(str(node) for node in self.symbol_tree))

    def optimize(self):
        raise NotImplementedError
