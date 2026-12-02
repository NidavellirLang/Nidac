"""Symbol type processors.

Each ``visit_<SymbolType>`` handler is called once per symbol while the tree is
walked. Handlers read from their children through the usual traversal arguments
and record findings; the type inference itself is not implemented yet.
"""

from semantic.symbol_types import Symbol
from utils.errors import NidavellirNotImplementedError
from utils.traversal import v_args

from .base import BaseProcessor
from semantic.symbol_types import AssignSymbol


class SymbolTypeProcessor(BaseProcessor):
    __only_namespace__ = True
    __require_visitor__ = False
    targets = (Symbol,)

    def visit_AssignSymbol(self, sym):
        if sym.type is None:
            value = sym.value
            if value is not None:
                sym.type = value.type

            if sym.type is None:
                raise Exception(sym.uses)
                raise NidavellirNotImplementedError(
                    f"Type inference for {type(sym).__name__} is not implemented",
                    getattr(sym.ast_node, "line", None),
                )

    @v_args(parent=True)
    def visit_BinaryOpSymbol(self, sym, parent):
        if sym.type is None:
            if isinstance(parent.this, AssignSymbol) and parent.this.type is not None:
                sym.type = parent.this.type

            elif sym.left.type == sym.right.type:
                sym.type = sym.left.type
            else:
                raise NidavellirNotImplementedError(
                    f"Type inference for {type(sym).__name__} is not implemented",
                    getattr(sym.ast_node, "line", None),
                )

    def visit(self, sym):
        pass

    # def on_end(self):
    #     print("\n".join(str(node) for node in self.ctx["symbol_tree"]))
