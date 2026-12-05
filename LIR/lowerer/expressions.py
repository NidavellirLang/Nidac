from HIR.irs import (
    BinaryOpIR,
    BooleanIR,
    CallIR,
    ExprIR,
    FunctionIR,
    FunctionRefIR,
    IdentifierIR,
    NoneIR,
    NumberIR,
    ParameterIR,
    StringLiteralIR,
    UnaryOpIR,
    VariableIR,
)
from language.binaryops import BinaryOp
from utils.errors import NidavellirInternalError, NidavellirNameError
from utils.traversal import v_args, vc_args

from ..lirs import (
    Alloca,
    Argument,
    Binary,
    Call,
    Compare,
    Constant,
    Function,
    FunctionRef,
    Store,
    Unary,
    Value,
)
from .base import LIRLowerer
from .buffer import InstructionBuffer


@vc_args(ctx=True)
class Expressions(LIRLowerer):
    __only_namespace__ = True
    targets = (ExprIR,)

    def visit_IdentifierIR(self, node):
        if node.name is None:
            raise NidavellirInternalError("name is None", node.ast_node.line)

        return node.name

    def visit_NumberIR(self, node):
        return Constant(value=node.value, type=node.type, id=self.alloc())

    def visit_BooleanIR(self, node):
        return Constant(value=node.value, type=node.type, id=self.alloc())

    def visit_StringLiteralIR(self, node):
        return Constant(value=node.value, type=node.type, id=self.alloc())

    def visit_NoneIR(self, node):
        return Constant(value=None, type=node.type, id=self.alloc())

    def visit_FunctionRefIR(self, node):
        return self._make_function_ref(node, node.name, node.type)

    def visit_ParameterIR(self, node):
        arg = Argument(name=node.name, type=node.type, id=self.alloc())
        alloca = Alloca(id=self.alloc(), type=node.type)

        self.block_manager.add_instruction(alloca)
        self.block_manager.add_instruction(Store(pointer=alloca, value=arg))
        self.scope_manager.add(node.name, alloca)

        return arg

    @v_args(childs=True)
    def visit_CallIR(self, node, childs):
        buffer = InstructionBuffer()
        function = self._function_ref(node, childs.target, buffer)
        args = [self.materialize(arg, buffer) for arg in childs.args]

        call = Call(
            function=function,
            args=args,
            id=self.alloc(),
            type=node.type,
        )
        buffer.append(call)
        self.block_manager.add_sequence(buffer)

        return call

    @v_args(childs=True)
    def visit_BinaryOpIR(self, node, childs):
        cls = Compare if node.op in BinaryOp.compare_ops() else Binary

        operation = cls(
            left=self.materialize(childs.left),
            op=node.op,
            right=self.materialize(childs.right),
            id=self.alloc(),
            type=node.type,
        )
        self.block_manager.add_instruction(operation)

        return operation

    @v_args(childs=True)
    def visit_UnaryOpIR(self, node, childs):
        operation = Unary(
            op=node.op,
            operand=self.materialize(childs.value),
            id=self.alloc(),
            type=node.type,
        )
        self.block_manager.add_instruction(operation)

        return operation

    def visit_VariableIR(self, node):
        name = node.name
        if isinstance(name, IdentifierIR):
            name = name.name

        if not isinstance(name, str):
            raise NotImplementedError(type(name))

        try:
            target = self.scope_manager.get(name)
        except KeyError:
            raise NidavellirNameError(f"Variable '{name}' not found") from None

        if isinstance(target, (Function, FunctionIR)):
            return self._make_function_ref(node, target.name, target.type)

        return target

    def _function_ref(self, node, target, buffer: InstructionBuffer) -> Value:
        if isinstance(target, (Function, FunctionIR)):
            return self._make_function_ref(node, target.name, target.type)

        if isinstance(target, str):
            target_type = getattr(node.target, "type", None)
            return self._make_function_ref(node, target, target_type)

        if isinstance(target, Value):
            return self.materialize(target, buffer)

        raise NotImplementedError(f"Unsupported call target: {type(target).__name__}")

    def _make_function_ref(self, node, name: str, target_type=None) -> FunctionRef:
        return FunctionRef(
            name=name,
            type=target_type or node.type,
            id=self.alloc(),
        )
