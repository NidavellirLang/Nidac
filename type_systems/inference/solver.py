from language.types import *
from utils.errors import *
from ..query.keys import TypeVar
from .constraints import *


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
            UnaryOperatorConstraint(op=op, operand=operand, result=result, line=line)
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

    def unify(self, left, right):
        left = self.resolve(left)
        right = self.resolve(right)

        if isinstance(left, TypeVar):
            self.bindings[left.id] = right
            return

        if isinstance(right, TypeVar):
            self.bindings[right.id] = left
            return

        if type(left) is not type(right):
            raise NidavellirTypeError(f"Cannot unify {left} with {right}")

    def solve(self):
        for constraint in self.constraints:
            constraint.apply(self)

        self.constraints.clear()

    def _resolve(self, typ):
        while isinstance(typ, TypeVar) and typ.binding is not None:
            typ = typ.binding

        return typ

    def finalize(self, typ):
        typ = self._resolve(typ)
        if isinstance(typ, TypeVar):
            return typ.binding if typ.binding is not None else typ
        if isinstance(typ, FunctionRefType):
            return FunctionRefType(
                return_type=self.finalize(typ.return_type),
                args_type=[self.finalize(a) for a in typ.args_type],
                is_user_defined=typ.is_user_defined,
                ptr=typ.ptr,
            )
        return typ
