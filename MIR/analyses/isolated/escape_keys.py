from dataclasses import dataclass, field as dc_field
from utils.tree_utils import TreeReprMixin
from language.states.escape import EscapeState


@dataclass(slots=True, repr=False)
class Frame(TreeReprMixin):
    func_id: int
    locals: dict[int, EscapeState] = dc_field(default_factory=dict)
    returned: set[int] = dc_field(default_factory=set)

    def update(self, value_id: int, state: EscapeState) -> bool:
        current = self.get(value_id)
        merged = EscapeState.merge(current, state)

        if merged is current:
            return False

        self.locals[value_id] = merged
        return True

    def Escape(self, value_id):
        return self.update(value_id, EscapeState.ESCAPES)

    def NoEscape(self, value_id):
        return self.update(value_id, EscapeState.NO_ESCAPE)

    def Unknown(self, value_id):
        self.locals.setdefault(value_id, EscapeState.UNKNOWN)

    def Risked(self, value_id):
        return self.update(value_id, EscapeState.RISKED_UNKNOWN)

    def get(self, value_id):
        return self.locals.get(value_id, EscapeState.UNKNOWN)


@dataclass(frozen=True, slots=True, kw_only=True)
class EscapeEquality:
    left_frame: Frame
    left_id: int
    right_frame: Frame
    right_id: int

    def process(self):
        left = self.left_frame.get(self.left_id)
        right = self.right_frame.get(self.right_id)

        merged = EscapeState.merge(left, right)

        changed = False

        changed |= self.left_frame.update(self.left_id, merged)
        changed |= self.right_frame.update(self.right_id, merged)

        return changed
