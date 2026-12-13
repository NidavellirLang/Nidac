from language.types import NoneType
from utils.traversal import v_args

from LIR.lirs import AllocaLIR, BasicBlockLIR

from .c_utils import *
from ...intrinsics import IntrinsicTransformer
from ...nodes import *


class InstructionMixin:
    intrinsics = IntrinsicTransformer()

    def _declare_assign(self, name, type_, value):
        return CGroup(
            body=(
                CVariableDecl(name=name, type=type_),
                CAssignment(name=name, value=value),
            )
        )

    @v_args(parent=True)
    def visit_AllocaLIR(self, node, parent):
        name = variable_id_to_name(node.id)

        if parent is not None and isinstance(parent.this, BasicBlockLIR):
            return CVariableDecl(name=name, type=node.type)

        return CVariable(name=name)

    @v_args(childs=True)
    def visit_StoreLIR(self, node, childs):
        name = childs.pointer.name
        value = childs.value
        return CAssignment(name=name, value=value)

    def visit_LoadLIR(self, node):
        assert isinstance(node.pointer, AllocaLIR)

        return CVariable(name=variable_id_to_name(node.pointer.id))

    def visit_FunctionRefLIR(self, node):
        return CIdentifier(name=function_id_to_name(node.func_id))

    @v_args(parent=True, childs=True)
    def visit_IntrinsicCallLIR(self, node, childs, parent):
        build = getattr(self.intrinsics, node.intrinsic.name, None)

        if build is None:
            raise NotImplementedError(
                f"intrinsic lowering not implemented: {node.intrinsic.name}"
            )

        call = build(childs.args)
        name = variable_id_to_name(node.id)

        if parent is not None and isinstance(parent.this, BasicBlockLIR):
            if isinstance(call, CGroup):
                return call

            if node.id is not None and not isinstance(node.type, NoneType):
                return self._declare_assign(name, node.type, call)

            return CExprStmt(expr=call)

        return CVariable(name=name)

    @v_args(parent=True, childs=True)
    def visit_CallLIR(self, node, childs, parent):
        assert isinstance(childs.function, (CIdentifier, CVariable, CFieldAccess))

        call = CCall(callee=childs.function, args=tuple(childs.args))
        name = variable_id_to_name(node.id)

        if parent is not None and isinstance(parent.this, BasicBlockLIR):
            if node.id is not None and not isinstance(node.type, NoneType):
                return self._declare_assign(name, node.type, call)

            return CExprStmt(expr=call)

        return CVariable(name=name)

    @v_args(parent=True, childs=True)
    def visit_BinaryLIR(self, node, childs, parent):
        assert parent is not None, "bare binary expression has no parent"

        return CBinaryOp(op=node.op, left=childs.left, right=childs.right)

    @v_args(parent=True)
    def visit_HeapAllocLIR(self, node, parent):
        alloc = CHeapAlloc(alloc_type=node.alloc_type, zeroed=node.zeroed)
        name = variable_id_to_name(node.id)

        if parent is not None and isinstance(parent.this, BasicBlockLIR):
            return self._declare_assign(name, node.type, alloc)

        return CVariable(name=name)
