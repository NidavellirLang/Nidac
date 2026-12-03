from utils.traversal import Parent, Traversal, vc_args
from utils import SysArgs
from .inference import QueryEngine, QueryKind, QueryKey
from .resolver import resolve_expression_type


@vc_args(ctx=True)
class TypeDefVisitor:
    def __init__(self, ctx):
        self.engine = QueryEngine(ctx)
        ctx["type_def_engine"] = self.engine
        self.engine.register_processor(
            QueryKind.TYPE_OF_EXPRESSION, resolve_expression_type
        )

    def visit(self, sym):
        print(sym.__class__.__name__)
        if sym.__class__.__name__ == "NumberSymbol":
            self.engine.execute(
                QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=sym.node_id)
            )

    def on_end(self):
        self.engine.solve()


@vc_args(ctx=True)
class TypeMerger:
    def __init__(self, ctx):
        self.engine = ctx["type_def_engine"]

    def visit(self, sym):
        if hasattr(sym, "value"):
            self.engine.finalize_symbol(sym.value)


class TypeDef(Traversal):
    PROCESSORS = (TypeDefVisitor,)
    # VISIT_ONCE = True


class TypeMerge(Traversal):
    PROCESSORS = (TypeMerger,)
    # VISIT_ONCE = True
