from dataclasses import dataclass
from language import BinaryOp, UnaryOp
from language.types import Type
from utils.errors import Line
from ..query.keys import TypeVar


@dataclass(slots=True)
class EqualityConstraint:
    left: Type | TypeVar
    right: Type | TypeVar
    line: Line

    def apply(self, solver):
        solver.unify(self.left, self.right)


@dataclass(slots=True)
class OperatorConstraint:
    op: BinaryOp
    left: Type | TypeVar
    right: Type | TypeVar
    result: Type | TypeVar
    line: Line

    def apply(self, solver):
        solver.resolve_binary_operator(
            self.op,
            self.left,
            self.right,
            self.result,
        )


@dataclass(slots=True)
class MemberAccessConstraint:
    target: Type | TypeVar
    name: str
    result: Type | TypeVar
    line: Line

    def apply(self, solver):
        solver.resolve_member_access(self.target, self.name, self.result, self.line)


@dataclass(slots=True)
class UnaryOperatorConstraint:
    op: UnaryOp
    operand: Type | TypeVar
    result: Type | TypeVar
    line: Line

    def apply(self, solver):
        solver.resolve_unary_operator(
            self.op,
            self.operand,
            self.result,
        )
