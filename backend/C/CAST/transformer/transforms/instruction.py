from utils.traversal import v_args

from LIR.lirs import Alloca, BasicBlock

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

    def visit_Load(self, node):
        assert isinstance(node.pointer, Alloca)

        return CVariable(name=id_to_name(node.pointer.id))

    def visit_FunctionRef(self, node):
        return CIdentifier(name=id_to_name(node.func_id, is_func=True))

    @v_args(parent=True, childs=True)
    def visit_Call(self, node, childs, parent):
        assert isinstance(childs.function, CIdentifier)

        call = CCall(callee=childs.function, args=tuple(childs.args))
        name = id_to_name(node.id)

        if parent is not None and isinstance(parent.this, BasicBlock):
            return CAssignment(name=name, value=call)

        return CVariable(name=name)
