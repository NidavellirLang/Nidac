from utils.traversal import v_args

from LIR.lirs import BasicBlock

from .c_utils import id_to_name
from ...nodes import *


class InstructionMixin:
    @v_args(parent=True)
    def visit_Alloca(self, node, parent):
        name = id_to_name(node.id)

        if parent is not None and isinstance(parent.this, BasicBlock):
            return CVariableDecl(name=name, type=node.type)

        return CVariable(name=name)

    @v_args(childs=True)
    def visit_Store(self, node, childs):
        name = childs.pointer.name
        value = childs.value
        return CAssignment(name=name, value=value)
