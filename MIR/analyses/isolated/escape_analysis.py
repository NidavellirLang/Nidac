from .escape_keys import Frame, EscapeEquality
from ...mirs import *
from ...result import EscapeResult, FrameResult, MIRAnalyzerResult

from types import MappingProxyType


class EscapeAnalyzer:
    def __init__(self, ctx):
        self.ctx = ctx
        self._reset()

    # ------------------------
    # --- Analyzer Helpers ---
    # ------------------------

    def on_start(self):
        self._reset()

    def _reset(self):
        self._module_frame = Frame("module")
        self._frames: dict[int | str, Frame] = {
            "module": self._module_frame,
        }
        self._frame_stack: list[Frame] = [self._module_frame]
        self._equalities: list[EscapeEquality] = []

    @property
    def _current_frame(self) -> Frame:
        return self._frame_stack[-1]

    def _get_frame(self, func_id) -> Frame:
        frame = self._frames.get(func_id)

        if frame is None:
            frame = Frame(func_id)
            self._frames[func_id] = frame

        return frame

    def enter_scope(self, node):
        frame = self._get_frame(node.id)
        self._frame_stack.append(frame)

        for arg in node.args:
            frame.Unknown(arg.id)

    def exit_scope(self, node):
        if len(self._frame_stack) > 1:
            self._frame_stack.pop()

    def _get_id(self, node):
        if hasattr(node, "target"):
            assert node.target is not None
            return node.target

        if hasattr(node, "id"):
            assert node.id is not None
            return node.id

        return None

    def _add_equality(
        self,
        left,
        right,
        left_frame=None,
        right_frame=None,
    ):
        assert left is not None and right is not None

        self._equalities.append(
            EscapeEquality(
                left_frame=left_frame or self._current_frame,
                right_frame=right_frame or self._current_frame,
                left_id=left,
                right_id=right,
            )
        )

    # ----------------
    # --- Visitors ---
    # ----------------

    def visit_FunctionMIR(self, node):
        pass

    def visit_DeclareMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._get_id(node.value)

        if value_id is not None:
            self._add_equality(target_id, value_id)

        self._current_frame.Unknown(target_id)

    def visit_GlobalDeclareMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._get_id(node.value)

        if value_id is not None:
            self._add_equality(target_id, value_id)

        self._current_frame.Escape(target_id)

    def visit_AssignMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._get_id(node.value)

        self._current_frame.Unknown(target_id)

        if value_id is not None:
            self._add_equality(target_id, value_id)

    def visit_GlobalAssignMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._get_id(node.value)

        self._current_frame.Escape(target_id)

        if value_id is not None:
            self._add_equality(target_id, value_id)

    def visit_ReturnMIR(self, node):
        value_id = self._get_id(node.value)

        if value_id is not None:
            self._current_frame.returned.add(value_id)

    # -------------------------
    # --- Function Relations ---
    # -------------------------

    def _resolve_callee(self, callee):
        if not isinstance(callee, VariableMIR):
            raise NotImplementedError(f"Unsupported callee: {type(callee).__name__}")

        fn = self.ctx["mir_index"].get(callee.target)

        if fn is None:
            raise LookupError(f"Function not found: {callee.target}")

        return fn

    def _link_args(self, args, fn):
        fn_frame = self._get_frame(fn.id)

        for call_arg, func_arg in zip(args, fn.args):
            call_id = self._get_id(call_arg)

            self._add_equality(
                call_id,
                func_arg.id,
                right_frame=fn_frame,
            )

    def visit_CallMIR(self, node):
        fn = self._resolve_callee(node.callee)
        self._link_args(node.args, fn)

    # ---------------------
    # --- Finalization ---
    # ---------------------

    def finalize(self) -> EscapeResult:
        changed = True

        while changed:
            changed = False

            for equality in self._equalities:
                if equality.process():
                    changed = True

        frames_result = MappingProxyType(
            {
                func_id: FrameResult(
                    locals=MappingProxyType(frame.locals.copy()),
                    returned=frozenset(frame.returned),
                )
                for func_id, frame in self._frames.items()
            }
        )

        escape_result = EscapeResult(frames=frames_result)

        return MIRAnalyzerResult(escape=escape_result)
