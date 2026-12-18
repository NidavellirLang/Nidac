from dataclasses import dataclass, field as dc_field
from utils.tree_utils import TreeReprMixin
from ...states import EscapeState


@dataclass(slots=True, repr=False)
class Frame(TreeReprMixin):
    func_id: int
    locals: dict[int, EscapeState] = dc_field(default_factory=dict)
    returned: set[int] = dc_field(default_factory=set)

    def Escape(self, id):
        self.set(id, EscapeState.ESCAPES)

    def NoEscape(self, id):
        self.set(id, EscapeState.NO_ESCAPE)

    def Unknown(self, id):
        self.set(id, EscapeState.UNKNOWN)

    def set(self, id, state):
        self.locals[id] = state

    def get(self, id):
        return self.locals.get(id, EscapeState.UNKNOWN)


@dataclass(frozen=True, slots=True, kw_only=True)
class EscapeEquality:
    left_frame: Frame
    left_id: int
    right_frame: Frame
    right_id: int

    def process(self):
        left = self.left_frame.get(self.left_id)
        right = self.right_frame.get(self.right_id)

        if left is right:
            return False

        if left is EscapeState.UNKNOWN:
            self.left_frame.set(self.left_id, right)
            return True

        if right is EscapeState.UNKNOWN:
            self.right_frame.set(self.right_id, left)
            return True

        raise AssertionError(f"Conflicting escape states: {left} != {right}")
