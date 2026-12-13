from AST.base import *
from utils.errors import *

from ....symbol_types import *
from language import IntrinsicRegistry
from ...helpers import v_args
from .base import BaseBuilder


class ExpressionBuilder(BaseBuilder):
    namespace = BaseBuilder
    targets = (ExprAST,)

    # visitors

    def visit_NumberAST(self, node):
        return self.create(
            NumberSymbol,
            node,
            value=node.value,
        )

    def visit_IdentifierAST(self, node):
        return self.create(
            IdentifierSymbol,
            node,
            name=node.name,
        )

    def visit_StringAST(self, node):
        return self.create(
            StringSymbol,
            node,
            value=node.value,
        )

    def visit_BooleanAST(self, node):
        return self.create(
            BooleanSymbol,
            node,
            value=node.value,
        )

    def visit_VariableAST(self, node):
        if node.name in IntrinsicRegistry:
            return self.create(
                IntrinsicVarSymbol,
                node,
                name=node.name,
                Intrinsic=IntrinsicRegistry[node.name],
            )

        # Binding (lookup resolution) is the analyzer's job; the builder
        # only creates the symbol.
        return self.create(
            VariableSymbol,
            node,
            name=node.name,
            lookup=None,
        )

    @v_args(childs=True)
    def visit_BinaryOpAST(self, node, childs):
        op = node.op
        return self.create(BinaryOpSymbol, node, op=op, **childs)

    @v_args(childs=True)
    def visit_UnaryOpAST(self, node, childs):
        op = node.op
        return self.create(UnaryOpSymbol, node, op=op, **childs)

    def _check_intrinsic(self, function_target):
        if not isinstance(function_target, IdentifierAST):
            return False

        return function_target.name in IntrinsicRegistry

    @v_args(childs=True)
    def visit_CallAST(self, node, childs):
        if isinstance(node.target, VariableAST):
            variablesym = childs["target"]
            if isinstance(variablesym, IntrinsicVarSymbol):
                return self.create(IntrinsicCallSymbol, node, **childs)

            # Target binding and arg linking are the analyzer's job.
            return self.create(CallSymbol, node, **childs)

        elif isinstance(node.target, FieldAccessAST):
            return self.create(
                CallSymbol,
                node,
                **childs,
            )
        else:
            raise Exception(node)

    @v_args(childs=True)
    def visit_FieldAccessAST(self, node, childs):
        return self.create(FieldAccessSymbol, node, **childs)
