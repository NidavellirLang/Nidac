from HIR.irs import *
from language.binaryops import BinaryOp
from language.types import BoundFunctionRefType
from utils.errors import NidavellirInternalError, NidavellirNameError

from ..lirs import *
from .lir_util import materialize

_COMPARE_OPS = frozenset(BinaryOp.compare_ops())


class Expressions:
    def __init__(self, lowerer):
        self.lowerer = lowerer
        self.block_manager = lowerer.block_manager
        self.id_alloc = lowerer.id_alloc

    def visit_IdentifierIR(self, node):
        if node.name is None:
            raise NidavellirInternalError("name is None", node.ast_node.line)

        return node.name

    def visit_NumberIR(self, node):
        return ConstantLIR(value=node.value, type=node.type, id=self.id_alloc.alloc())

    def visit_BooleanIR(self, node):
        return ConstantLIR(value=node.value, type=node.type, id=self.id_alloc.alloc())

    def visit_StringLiteralIR(self, node):
        return ConstantLIR(value=node.value, type=node.type, id=self.id_alloc.alloc())

    def visit_NoneIR(self, node):
        return ConstantLIR(value=None, type=node.type, id=self.id_alloc.alloc())

    def visit_FunctionRefIR(self, node):
        return self._make_function_ref(node, self._function_id(node.name), node.type)

    def visit_ParameterIR(self, node):
        arg = ArgumentLIR(name=node.name, type=node.type, id=self.id_alloc.alloc())
        alloca = AllocaLIR(id=self.id_alloc.alloc(), type=node.type)

        self.block_manager.add_instruction(alloca)
        self.block_manager.add_instruction(StoreLIR(pointer=alloca, value=arg))
        self.scope_manager.add(node.name, alloca)

        return arg

    def visit_VariableIR(self, node):
        name = node.name

        try:
            target = self.scope_manager.get(name)
        except KeyError:
            raise NidavellirNameError(f"Variable '{name}' not found") from None

        if isinstance(target, (FunctionLIR, FunctionIR)):
            return self._make_function_ref(node, self._function_id(target), target.type)

        return target

    def visit_CallIR(self, node):
        target = self.lowerer.lower_expr(node.target)

        if isinstance(getattr(target, "type", None), BoundFunctionRefType):
            return self.lowerer.classes.lower_bound_call(target, node.args, node.type)

        args = [self.lowerer.lower_expr(arg) for arg in node.args]
        function = self._function_ref(node, target)
        args = [materialize(self.block_manager, self.id_alloc, arg) for arg in args]

        call = CallLIR(
            function=function, args=args, id=self.id_alloc.alloc(), type=node.type
        )
        self.block_manager.add_instruction(call)

        return call

    def visit_IntrinsicCallIR(self, node):
        args = [self.lowerer.lower_expr(arg) for arg in node.args]
        args = [materialize(self.block_manager, self.id_alloc, arg) for arg in args]

        call = IntrinsicCallLIR(
            intrinsic=node.intrinsic,
            args=args,
            id=self.id_alloc.alloc(),
            type=node.type,
        )
        self.block_manager.add_instruction(call)

        return call

    def visit_BinaryOpIR(self, node):
        left = self.lowerer.lower_expr(node.left)
        right = self.lowerer.lower_expr(node.right)

        cls = CompareLIR if node.op in _COMPARE_OPS else BinaryLIR
        operation = cls(
            left=materialize(self.block_manager, self.id_alloc, left),
            op=node.op,
            right=materialize(self.block_manager, self.id_alloc, right),
            id=self.id_alloc.alloc(),
            type=node.type,
        )
        self.block_manager.add_instruction(operation)

        return operation

    def visit_UnaryOpIR(self, node):
        operand = materialize(
            self.block_manager, self.id_alloc, self.lowerer.lower_expr(node.value)
        )
        operation = UnaryLIR(
            op=node.op, operand=operand, id=self.id_alloc.alloc(), type=node.type
        )
        self.block_manager.add_instruction(operation)

        return operation

    def _function_id(self, target):
        if isinstance(target, FunctionLIR):
            return target.id

        if isinstance(target, FunctionIR):
            return self.lowerer.function_ids[id(target)]

        if isinstance(target, str):
            try:
                resolved = self.scope_manager.get(target)
            except KeyError:
                raise NidavellirNameError(f"Variable '{target}' not found") from None

            return self._function_id(resolved)

        raise NotImplementedError(type(target))

    def _function_ref(self, node, target) -> ValueLIR:
        if isinstance(target, (FunctionLIR, FunctionIR)):
            return self._make_function_ref(node, self._function_id(target), target.type)

        if isinstance(target, str):
            target_type = getattr(node.target, "type", None)
            return self._make_function_ref(node, self._function_id(target), target_type)

        if isinstance(target, ValueLIR):
            return materialize(self.block_manager, self.id_alloc, target)

        raise NotImplementedError(f"Unsupported call target: {type(target).__name__}")

    def _make_function_ref(self, node, func_id: int, target_type=None) -> FunctionRefLIR:
        return FunctionRefLIR(
            func_id=func_id,
            type=target_type or node.type,
            id=self.id_alloc.alloc(),
        )
