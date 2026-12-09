from language.types import *
from language import BinaryOp, UnaryOp
from utils.errors import *
from ..query.keys import TypeVar
from .constraints import *

_OP_SYMBOLS = {
    BinaryOp.ADD: "+",
    BinaryOp.SUB: "-",
    BinaryOp.MUL: "*",
    BinaryOp.DIV: "/",
    BinaryOp.MOD: "%",
    BinaryOp.AND: "and",
    BinaryOp.OR: "or",
}


class ConstraintSolver:
    def __init__(self):
        self.constraints = []
        self.bindings = {}

    def add_equality(self, left, right, line=None):
        self.constraints.append(EqualityConstraint(left=left, right=right, line=line))

    def add_operator(self, op, left, right, result, line=None):
        self.constraints.append(
            OperatorConstraint(op=op, left=left, right=right, result=result, line=line)
        )

    def add_unary(self, op, operand, result, line=None):
        self.constraints.append(
            UnaryOperatorConstraint(
                op=op,
                operand=operand,
                result=result,
                line=line,
            )
        )

    def _operator_result(self, op, left, right, line=None):
        if op in BinaryOp.compare_ops():
            return BooleanType()

        if op in (BinaryOp.AND, BinaryOp.OR):
            if isinstance(left, BooleanType) and isinstance(right, BooleanType):
                return BooleanType()

        elif op in (
            BinaryOp.ADD,
            BinaryOp.SUB,
            BinaryOp.MUL,
            BinaryOp.DIV,
            BinaryOp.MOD,
        ):
            if isinstance(left, (IntType, FloatType)) and isinstance(
                right, (IntType, FloatType)
            ):
                if isinstance(left, FloatType) or isinstance(right, FloatType):
                    return FloatType()

                if op == BinaryOp.DIV:
                    return FloatType()

                return IntType()

        raise NidavellirTypeError(
            f"Invalid operands for operator '{_OP_SYMBOLS.get(op, op.name)}': "
            f"{left} and {right}",
            line=line,
        )

    def resolve(self, typ):
        if not isinstance(typ, TypeVar):
            return typ

        binding = self.bindings.get(typ.id)

        if binding is None:
            return typ

        resolved = self.resolve(binding)
        self.bindings[typ.id] = resolved
        return resolved

    def unify(self, left, right, line=None):
        left_var = left if isinstance(left, TypeVar) else None
        right_var = right if isinstance(right, TypeVar) else None

        left = self.resolve(left)
        right = self.resolve(right)

        if left is right:
            return

        if isinstance(left, TypeVar):
            self.bindings[left.id] = right
            return

        if isinstance(right, TypeVar):
            self.bindings[right.id] = left
            return

        if type(left) is not type(right):
            locations = [
                var.line
                for var in (left_var, right_var)
                if var is not None and var.line is not None
            ]

            if line is not None:
                locations.append(line)

            raise NidavellirTypeError(
                f"Cannot unify {left} with {right}", lines=locations
            )

    def solve(self):
        # Fixpoint: operator constraints whose operands are still TypeVars
        # are deferred and retried once later bindings resolve them.
        while self.constraints:
            pending = []
            binding_count = len(self.bindings)

            for constraint in self.constraints:
                if isinstance(constraint, EqualityConstraint):
                    self.unify(constraint.left, constraint.right, constraint.line)

                elif isinstance(constraint, OperatorConstraint):
                    left = self.resolve(constraint.left)
                    right = self.resolve(constraint.right)

                    if isinstance(left, TypeVar) or isinstance(right, TypeVar):
                        pending.append(constraint)
                        continue

                    result = self._operator_result(
                        constraint.op,
                        left,
                        right,
                        getattr(constraint, "line", None),
                    )

                    self.unify(
                        constraint.result, result, line=getattr(constraint, "line", None)
                    )

                elif isinstance(constraint, UnaryOperatorConstraint):
                    pending.append(constraint)

            self.constraints = pending

            if not pending or len(self.bindings) == binding_count:
                break

    def _resolve(self, typ):
        return self.resolve(typ)

    def finalize(self, typ):
        typ = self.resolve(typ)

        # Unconstrained after the fixpoint: fall back instead of leaking
        # a TypeVar into later stages.
        if isinstance(typ, TypeVar):
            return NoneType()

        if isinstance(typ, FunctionRefType):
            return FunctionRefType(
                return_type=self.finalize(typ.return_type),
                args_type=[self.finalize(a) for a in typ.args_type],
                is_user_defined=typ.is_user_defined,
                ptr=typ.ptr,
            )

        return typ
