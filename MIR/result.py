from utils.tree_utils import TreeReprMixin
from dataclasses import dataclass, field as dc_field
from language.states.escape import EscapeState

from typing import Mapping


@dataclass(frozen=True, slots=True, repr=False)
class FrameResult(TreeReprMixin):
    locals: Mapping[int, EscapeState]
    returned: frozenset[int]

    def get(self, value_id: int) -> EscapeState:
        return self.locals.get(value_id, EscapeState.UNKNOWN)

    def returns(self, value_id: int) -> bool:
        return value_id in self.returned


@dataclass(frozen=True, slots=True, repr=False)
class EscapeResult(TreeReprMixin):
    frames: Mapping[int | str, FrameResult]

    def get_frame(self, func_id: int | str) -> FrameResult | None:
        return self.frames.get(func_id)

    def get(self, func_id: int | str, value_id: int) -> EscapeState:
        frame = self.get_frame(func_id)
        if frame is None:
            return EscapeState.UNKNOWN

        return frame.get(value_id)

    def returns(self, func_id: int | str, value_id: int) -> bool:
        frame = self.get_frame(func_id)
        return frame is not None and frame.returns(value_id)


@dataclass(frozen=True, slots=True, repr=False)
class LifetimeResult(TreeReprMixin):
    pass


@dataclass(frozen=True, slots=True, repr=False)
class DeclareResult(TreeReprMixin):
    required_declarations: frozenset[int]


@dataclass(frozen=True, slots=True, repr=False)
class BoundMethodRessult(TreeReprMixin):
    methods: set[int]


@dataclass(slots=True, repr=False)
class MIRAnalyzerResult(TreeReprMixin):
    escape: EscapeResult | None = None
    lifetime: LifetimeResult | None = None
    declare: DeclareResult | None = None
    bound_method: BoundMethodRessult | None = None
