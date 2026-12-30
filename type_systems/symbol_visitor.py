from utils.traversal import Parent, Traversal, vc_args
from utils import SysArgs
from utils.errors import *
from semantic.symbol_types import MergeAssignmentSymbol
from .query import QueryEngine, QueryKind, QueryKey
from .resolvers import RESOLVERS
from language.types import *


@vc_args(ctx=True)
class TypeDefVisitor:
    def __init__(self, ctx):
        self.engine = QueryEngine(ctx)
        for resolver_class in RESOLVERS:
            cls = resolver_class()
            if not hasattr(cls, "register"):
                raise TypeError(f"{resolver_class} does not have register method")

            cls.register(self.engine)

        self.finalize_waiters = []

    def visit(self, sym):
        if sym.node_id is None:
            raise NidavellirInternalError(f"Symbol node_id is None: {sym}")

        self.engine.execute(
            QueryKey(kind=QueryKind.TYPE_OF_EXPRESSION, target_id=sym.node_id)
        )

        self.finalize_waiters.append(sym)

        if isinstance(sym, MergeAssignmentSymbol) and sym.merge_sym is not None:
            declared = sym.merge_sym.declared

            if declared is not None:
                self.finalize_waiters.append(declared)

    def finalize_symbols(self):
        for sym in self.finalize_waiters:
            self.engine.finalize_symbol(sym)

    def on_finished(self):
        self.engine.solve()
        self.finalize_symbols()

        return self.engine


class TypeDef(Traversal):
    PROCESSORS = (TypeDefVisitor,)
    # VISIT_ONCE = True
