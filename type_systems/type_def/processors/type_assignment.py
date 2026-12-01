from semantic.symbol_types import *
from utils.errors import *
from utils.traversal import v_args

from language.types import *
from language import BinaryOp

from .base import BaseProcessor


class TypeAssignments(BaseProcessor):
    __only_namespace__ = True
    targets = (NumberSymbol, StringSymbol, BooleanSymbol)

    @v_args(parent=True)
    def visit_NumberSymbol(self, node, parent):
        if isinstance(parent.this, AssignSymbol):
            type = parent.this.type
            if isinstance(type, (IntType, FloatType)):
                node.type = type
                return

        number = node.value
        if isinstance(number, int):
            node.type = IntType()
        elif isinstance(number, float):
            node.type = FloatType()
        else:
            raise NidavellirTypeError("Invalid number type")

    def visit_StringSymbol(self, node):
        node.type = StringType()

    @v_args(parent=True)
    def visit_BooleanSymbol(self, node, parent):
        if isinstance(parent.this, AssignSymbol):
            type = parent.this.type
            if isinstance(type, BooleanType):
                node.type = type
                return

        node.type = BooleanType()
