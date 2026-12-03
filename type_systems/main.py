# from .type_def import AutoTypeDefEngine
from utils import SysArgs
from .inference import QueryEngine, QueryKind, QueryKey
from .resolver import resolve_expression_type
from .symbol_visitor import TypeDef, TypeMerge


class TypeSystem:
    def __init__(self, symbol_tree, ctx=None, optimization=False):
        self.symbol_tree = symbol_tree
        self.ctx = ctx

        self.type_def()

        if optimization:
            self.optimize()

    def type_def(self):
        # self.tde = AutoTypeDefEngine(self.symbol_tree, ctx=self.ctx)
        # self.tde.run()
        # self.engine = QueryEngine(self.ctx, self.symbol_tree)

        # self.engine.register_processor(
        #     QueryKind.TYPE_OF_EXPRESSION, resolve_expression_type
        # )

        # for sym in self.symbol_tree:
        #     # self.engine.execute(
        #     #     QueryKey(
        #     #         kind=QueryKind.TYPE_OF_EXPRESSION, target_id=sym.ast_node.node_id
        #     #     )
        #     # )
        #     if hasattr(sym, "value"):
        #         self.engine.execute(
        #             QueryKey(
        #                 kind=QueryKind.TYPE_OF_EXPRESSION,
        #                 target_id=sym.value.ast_node.node_id,
        #             )
        #         )

        # self.engine.solve()
        # for sym in self.symbol_tree:
        #     if hasattr(sym, "value"):
        #         self.engine.finalize_symbol(sym.value)

        self.tdv = TypeDef(self.ctx)
        self.tdv.run(self.symbol_tree)

        self.tmr = TypeMerge(self.ctx)
        self.tmr.run(self.symbol_tree)

        if SysArgs.dump_type_engine:
            print("===== SYMBOL TREE =====")
            print("\n".join(str(node) for node in self.symbol_tree))

    def optimize(self):
        raise NotImplementedError
