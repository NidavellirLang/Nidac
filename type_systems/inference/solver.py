from language.magics import MagicKind
from language.types import *
from language import BinaryOp, UnaryOp
from utils.errors import *
from ..query.keys import FunctionRefTypeVar, TypeVar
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

    def add_member_access(self, target, name, result, line=None):
        self.constraints.append(
            MemberAccessConstraint(target=target, name=name, result=result, line=line)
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

    def _member_type(self, target, name):
        ref = target.ref

        if name in ref.fields:
            return ref.fields[name]

        sig = ref.methods.get(name)

        if sig is None:
            kind = MagicKind.find(name)
            sig = ref.magics.get(kind) if kind is not None else None

        # Snapshot signatures already carry the receiver in self_type and
        # exclude it from args_type; bound access returns them as-is.
        return sig

    def _apply_member_access(self, constraint, target):
        locations = [
            loc
            for loc in (getattr(constraint.target, "line", None), constraint.line)
            if loc is not None
        ]

        if not isinstance(target, ClassType):
            raise NidavellirTypeError(
                f"Cannot access field '{constraint.name}' on {target}",
                lines=locations,
            )

        member = self._member_type(target, constraint.name)

        if member is None:
            raise NidavellirTypeError(
                f"Class '{target.ref.debug_name or '?'}' has no member '{constraint.name}'",
                lines=locations,
            )

        self.unify(constraint.result, member, line=constraint.line)

    def resolve_member_access(self, target, name, result, line=None):
        target = self.resolve(target)

        if isinstance(target, TypeVar):
            return

        constraint = MemberAccessConstraint(
            target=target, name=name, result=result, line=line
        )
        self._apply_member_access(constraint, target)

    def resolve(self, typ):
        if not isinstance(typ, TypeVar):
            return typ

        binding = self.bindings.get(typ.id)

        if binding is None:
            return typ

        resolved = self.resolve(binding)
        self.bindings[typ.id] = resolved
        return resolved

    def _occurs(self, var_id, typ):
        typ = self.resolve(typ)

        if isinstance(typ, FunctionRefTypeVar):
            return (
                typ.id == var_id
                or (
                    typ.return_type is not None
                    and self._occurs(var_id, typ.return_type)
                )
                or any(self._occurs(var_id, arg) for arg in typ.args_type)
            )

        if isinstance(typ, TypeVar):
            return typ.id == var_id

        if isinstance(typ, BoundFunctionRefType):
            return (
                (typ.self_type is not None and self._occurs(var_id, typ.self_type))
                or self._occurs(var_id, typ.return_type)
                or any(self._occurs(var_id, arg) for arg in typ.args_type)
            )

        if isinstance(typ, FunctionRefType):
            return self._occurs(var_id, typ.return_type) or any(
                self._occurs(var_id, arg) for arg in typ.args_type
            )

        return False

    def _bind(self, var, typ, line=None):
        if self._occurs(var.id, typ):
            locations = [loc for loc in (var.line, line) if loc is not None]

            raise NidavellirTypeError(
                f"Cannot unify {typ} with itself: recursive type is not supported",
                lines=locations,
            )

        self.bindings[var.id] = typ

    def unify(self, left, right, line=None):
        left_var = left if isinstance(left, TypeVar) else None
        right_var = right if isinstance(right, TypeVar) else None

        left = self.resolve(left)
        right = self.resolve(right)

        if left is right:
            return

        if isinstance(left, TypeVar) and not isinstance(left, FunctionRefTypeVar):
            self._bind(left, right, line=line)
            return

        if isinstance(right, TypeVar) and not isinstance(right, FunctionRefTypeVar):
            self._bind(right, left, line=line)
            return

        locations = [
            var.line
            for var in (left_var, right_var)
            if var is not None and var.line is not None
        ]

        if line is not None:
            locations.append(line)

        if isinstance(left, FunctionRefTypeVar) or isinstance(
            right, FunctionRefTypeVar
        ):
            var, other = (
                (left, right) if isinstance(left, FunctionRefTypeVar) else (right, left)
            )

            if not isinstance(
                other, (FunctionRefType, BoundFunctionRefType, FunctionRefTypeVar)
            ):
                raise NidavellirTypeError(
                    f"Cannot unify {left} with {right}", lines=locations
                )

            if len(var.args_type) != len(other.args_type):
                raise NidavellirTypeError(
                    f"Cannot unify {left} with {right}: "
                    f"different argument counts "
                    f"({len(var.args_type)} vs {len(other.args_type)})",
                    lines=locations,
                )

            self._bind(var, other, line=line)

            for var_arg, other_arg in zip(var.args_type, other.args_type):
                self.unify(var_arg, other_arg, line=line)

            if var.return_type is not None and other.return_type is not None:
                self.unify(var.return_type, other.return_type, line=line)

            return

        if isinstance(left, (FunctionRefType, BoundFunctionRefType)) and isinstance(
            right, (FunctionRefType, BoundFunctionRefType)
        ):
            if len(left.args_type) != len(right.args_type):
                raise NidavellirTypeError(
                    f"Cannot unify {left} with {right}: "
                    f"different argument counts "
                    f"({len(left.args_type)} vs {len(right.args_type)})",
                    lines=locations,
                )

            self.unify(left.return_type, right.return_type, line=line)

            for left_arg, right_arg in zip(left.args_type, right.args_type):
                self.unify(left_arg, right_arg, line=line)

            left_self = getattr(left, "self_type", None)
            right_self = getattr(right, "self_type", None)

            if left_self is not None and right_self is not None:
                self.unify(left_self, right_self, line=line)

            return

        if type(left) is not type(right):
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
                        constraint.result,
                        result,
                        line=getattr(constraint, "line", None),
                    )

                elif isinstance(constraint, MemberAccessConstraint):
                    target = self.resolve(constraint.target)

                    if isinstance(target, TypeVar):
                        pending.append(constraint)
                        continue

                    self._apply_member_access(constraint, target)

                elif isinstance(constraint, UnaryOperatorConstraint):
                    pending.append(constraint)

            self.constraints = pending

            if not pending or len(self.bindings) == binding_count:
                break

    def _resolve(self, typ):
        return self.resolve(typ)

    def _finalize_ref(self, ref, memo):
        if id(ref) in memo:
            return memo[id(ref)]

        out = ClassRefType(
            class_id=ref.class_id,
            debug_name=ref.debug_name,
            is_user_defined=ref.is_user_defined,
            ptr=ref.ptr,
        )
        memo[id(ref)] = out

        out.args_type = [self.finalize(a, memo) for a in ref.args_type]
        out.fields = {k: self.finalize(v, memo) for k, v in ref.fields.items()}
        out.methods = {k: self.finalize(v, memo) for k, v in ref.methods.items()}
        out.magics = {k: self.finalize(v, memo) for k, v in ref.magics.items()}

        return out

    def finalize(self, typ, _memo=None):
        typ = self.resolve(typ)

        # Unconstrained after the fixpoint: fall back instead of leaking
        # a TypeVar into later stages.
        if isinstance(typ, TypeVar):
            return NoneType()

        if _memo is None:
            _memo = {}

        if id(typ) in _memo:
            return _memo[id(typ)]

        if isinstance(typ, ClassType):
            out = ClassType(
                ref=typ.ref,
                is_user_defined=typ.is_user_defined,
                ptr=typ.ptr,
            )
            _memo[id(typ)] = out

            return out

        if isinstance(typ, ClassRefType):
            return self._finalize_ref(typ, _memo)

        if isinstance(typ, (FunctionRefType, BoundFunctionRefType)):
            out = type(typ)(
                return_type=NoneType(),
                is_user_defined=typ.is_user_defined,
                ptr=typ.ptr,
                function_id=typ.function_id,
            )
            _memo[id(typ)] = out

            out.return_type = self.finalize(typ.return_type, _memo)
            out.args_type = [self.finalize(a, _memo) for a in typ.args_type]

            if isinstance(typ, BoundFunctionRefType) and typ.self_type is not None:
                out.self_type = self.finalize(typ.self_type, _memo)

            return out

        return typ
