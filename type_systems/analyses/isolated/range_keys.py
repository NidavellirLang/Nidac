from dataclasses import dataclass, field as dc_field

from language.binaryops import BinaryOp, UnaryOp
from utils.tree_utils import TreeReprMixin

from ...result import UNDEFINED_RANGE, UndefinedRange

__all__ = [
    "RangeFrame",
    "RangeEquality",
    "RangeBinaryOp",
    "RangeUnaryOp",
    "UndefinedRange",
    "UNDEFINED_RANGE",
]


@dataclass(slots=True, repr=False)
class RangeFrame(TreeReprMixin):
    func_id: int | None
    locals: dict[int, list[int | float]] = dc_field(default_factory=dict)

    def update(self, value_id: int, values: list[int | float]) -> bool:
        current = self.locals.setdefault(value_id, [])
        changed = False

        for value in values:
            if value not in current:
                current.append(value)
                changed = True

        return changed

    def get(self, value_id: int) -> list[int | float]:
        return self.locals.get(value_id, [])


@dataclass(frozen=True, slots=True, kw_only=True)
class RangeEquality(TreeReprMixin):
    left_frame: RangeFrame
    left_id: int
    right_frame: RangeFrame
    right_id: int

    def process(self) -> bool:
        left = self.left_frame.get(self.left_id)
        right = self.right_frame.get(self.right_id)

        changed = False

        changed |= self.left_frame.update(self.left_id, right)
        changed |= self.right_frame.update(self.right_id, left)

        return changed


@dataclass(frozen=True, slots=True, kw_only=True)
class RangeBinaryOp(TreeReprMixin):
    left_frame: RangeFrame
    left_id: int

    right_frame: RangeFrame
    right_id: int

    result_frame: RangeFrame
    result_id: int

    operator: BinaryOp

    def process(self) -> bool:
        left = self.left_frame.get(self.left_id)
        right = self.right_frame.get(self.right_id)

        if not left or not right:
            return False

        results = []

        for lhs in left:
            for rhs in right:
                results.append(self._calculate(lhs, rhs))

        return self.result_frame.update(self.result_id, results)

    def _calculate(self, left: int | float, right: int | float):
        if self.operator is BinaryOp.ADD:
            return left + right
        if self.operator is BinaryOp.SUB:
            return left - right
        if self.operator is BinaryOp.MUL:
            return left * right
        if self.operator is BinaryOp.DIV:
            return left / right
        if self.operator is BinaryOp.MOD:
            return left % right

        raise NotImplementedError(f"Unsupported binary operator: {self.operator}")


@dataclass(frozen=True, slots=True, kw_only=True)
class RangeUnaryOp(TreeReprMixin):
    operand_frame: RangeFrame
    operand_id: int

    result_frame: RangeFrame
    result_id: int

    operator: UnaryOp

    def process(self) -> bool:
        values = self.operand_frame.get(self.operand_id)

        if not values:
            return False

        results = [self._calculate(value) for value in values]

        return self.result_frame.update(self.result_id, results)

    def _calculate(self, value: int | float):
        if self.operator is UnaryOp.NEG:
            return -value
        if self.operator is UnaryOp.POS:
            return value

        raise NotImplementedError(f"Unsupported unary operator: {self.operator}")
