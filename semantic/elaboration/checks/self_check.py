from utils.errors import *
from AST.base import *
from ..helpers import v_args


class SelfCheck:
    targets = (FunctionAST,)

    @v_args(parent=True)
    def visit_FunctionAST(self, node, parent):
        if (
            parent is not None
            and isinstance(parent.this, ClassAST)
            and len(node.args) == 0
        ):
            raise NidavellirSemanticError(
                "Functions in classes must have at least one argument", node.line
            )
