from language.types import FunctionRefType, NoneType
from utils.traversal import v_args

from LIR.lirs import FunctionLIR, NodeLIR

from .terminator import TerminatorMixin
from .value import ValueMixin
from .instruction import InstructionMixin
from .c_utils import *

from ...nodes import *


class CTranspiler(ValueMixin, TerminatorMixin, InstructionMixin):
    targets = (NodeLIR,)

    def __init__(self):
        self.root = None

    @v_args(childs=True)
    def visit_ModuleLIR(self, node, childs):
        functions = tuple(childs.functions)

        if "initializer" in childs:
            functions += (childs.initializer,)

        self.root = functions
        return self.root

    @v_args(parent=True)
    def visit_ArgumentLIR(self, node, parent):
        name = variable_id_to_name(node.id)

        if parent is not None and isinstance(parent.this, FunctionLIR):
            return CParam(name=name, type=node.type)

        return CVariable(name=name)

    @v_args(parent=True, childs=True)
    def visit_FunctionLIR(self, node, childs, parent):
        if isinstance(node.type, FunctionRefType):
            return_type = node.type.return_type
        else:
            return_type = node.type

        assert return_type

        is_initializer = (
            parent is not None and getattr(parent.this, "initializer", None) is node
        )
        name = "main" if is_initializer else function_id_to_name(node.id)

        return CFunctionDecl(
            name=name,
            params=tuple(childs.args),
            body=tuple(childs.blocks),
            return_type=return_type,
        )

    @v_args(childs=True)
    def visit_BasicBlockLIR(self, node, childs):
        # Bare expressions (materialized loads, pure binary ops) have no
        # statement form; their values surface through operand inlining.
        body = tuple(
            ins for ins in childs.instructions if not isinstance(ins, CExpr)
        )

        if "terminator" in childs:
            body += (childs.terminator,)

        return CBlock(label=block_id_to_name(node.id), body=body)

    def on_finished(self):
        return self.root
