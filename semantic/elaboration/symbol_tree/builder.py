from .symbol_table import Scope, SymbolTableManager
from ...symbol_types import *
from ..helpers import vc_args, v_args
from .builders.base import BaseBuilder
from language.types import *
from utils.errors import *
from AST.base import *


@vc_args(ctx=True)
class SymbolTreeBuilder(BaseBuilder):
    __slots__ = ("symbol_table", "symbol_tree", "ctx")

    def __init__(self, ctx):
        self.ctx = ctx
        self.symbol_table = SymbolTableManager()
        ctx["symbol_table"] = self.symbol_table

        # Top level symbols; handed back through on_finished.
        self.symbol_tree = []

    def on_finished(self):
        return self.symbol_table, self.symbol_tree

    def resolve_NamedTypeAST(self, ast):
        type_cls = TypeResolver.resolve_simple_type(
            ast.name, ptr=ast.pointers, is_user_defined=True
        )

        if type_cls is None:
            raise NidavellirInternalError(
                f"Cannot resolve type: {ast.name}",
                line=ast.line,
            )

        return type_cls

    def resolve_FuncTypeAST(self, ast):
        if ast.ret is None:
            raise NidavellirInternalError(
                "Function type must have a return type",
                line=ast.line,
            )

        arg_types = [self.resolve_type(arg) for arg in ast.params]

        return FunctionRefType(
            args_type=arg_types,
            return_type=self.resolve_type(ast.ret),
            is_user_defined=True,
        )

    def resolve_type(self, typ):
        resolver = getattr(self, f"resolve_{type(typ).__name__}", None)

        if resolver is None:
            raise NidavellirInternalError(
                f"Cannot resolve type: {type(typ).__name__}",
                line=typ.line,
            )

        return resolver(typ)

    @v_args(parent=True)
    def visit(self, node, parent=None):
        symbol = self.symbol_table.lookup_symbol_id(self.get_id(node))
        if symbol is None:
            raise NidavellirInternalError(
                f"Symbol not created for: {node.__class__.__name__}", line=node.line
            )
        if parent is None:
            self.symbol_tree.append(symbol)

        if hasattr(node, "type") and isinstance(symbol.type, AST):
            symbol.type = self.resolve_type(node.type)
