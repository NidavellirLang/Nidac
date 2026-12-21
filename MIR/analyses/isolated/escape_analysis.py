from types import MappingProxyType

from .escape_keys import Frame, EscapeEquality
from language.states.escape import EscapeState
from language.magics import MagicKind

from ...mirs import *
from ...result import EscapeResult, FrameResult, MIRAnalyzerResult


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

    def _get_class_initializer(self, node):
        assert isinstance(node, ClassMIR)
        assert node.magics is not None

        return node.magics.get(MagicKind.INITIALIZER)

    def _get_id(self, node):
        if isinstance(node, FieldAccessMIR):
            return None

        if hasattr(node, "target"):
            assert isinstance(node.target, int)
            return node.target

        if hasattr(node, "id"):
            assert isinstance(node.id, int)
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
                left_frame=(self._current_frame if left_frame is None else left_frame),
                right_frame=(
                    self._current_frame if right_frame is None else right_frame
                ),
                left_id=left,
                right_id=right,
            )
        )

    # ----------------
    # --- Scopes ---
    # ----------------

    def enter_scope(self, node):
        if not isinstance(node, FunctionMIR):
            return

        frame = self._get_frame(node.id)
        self._frame_stack.append(frame)

        for arg in node.args:
            frame.Unknown(arg.id)

    def exit_scope(self, node):
        if isinstance(node, FunctionMIR) and len(self._frame_stack) > 1:
            self._frame_stack.pop()

    # ----------------
    # --- Visitors ---
    # ----------------

    def visit_FunctionMIR(self, node):
        pass

    def visit_ClassMIR(self, node):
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

    def visit_FieldAssignMIR(self, node):
        value_id = self._get_id(node.value)

        if value_id is not None:
            self._current_frame.Escape(value_id)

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
        is_class = False

        if isinstance(fn, ClassMIR):
            fn = self._get_class_initializer(fn)
            if fn is None:
                return None, None

            is_class = True

        if fn is None:
            raise LookupError(f"Function not found: {callee.target}")

        return is_class, fn

    def _link_args(self, args, fn, is_class):
        fn_frame = self._get_frame(fn.id)
        fn_args = fn.args[1:] if is_class else fn.args

        for call_arg, func_arg in zip(args, fn_args):
            call_id = self._get_id(call_arg)
            assert call_id is not None

            self._add_equality(
                call_id,
                func_arg.id,
                right_frame=fn_frame,
            )

    def visit_CallMIR(self, node):
        is_class, fn = self._resolve_callee(node.callee)

        if is_class is None or fn is None:
            return

        self._link_args(node.args, fn, is_class)

    # ----------------------
    # --- Intrinsic Calls ---
    # ----------------------

    def _link_intrinsic_args(self, args, escape: EscapeState | dict):
        for index, arg in enumerate(args):
            if isinstance(escape, dict):
                state = escape.get(index, EscapeState.UNKNOWN)
            else:
                state = escape

            arg_id = self._get_id(arg)
            if arg_id is not None:
                self._current_frame.update(arg_id, state)

    def visit_IntrinsicCallMIR(self, node):
        assert node.intrinsic is not None
        self._link_intrinsic_args(node.args, node.intrinsic.escape)

    # ---------------------
    # --- Finalization ---
    # ---------------------

    def _resolve_equalities(self):
        changed = True

        while changed:
            changed = False

            for equality in self._equalities:
                if equality.process():
                    changed = True

    def _resolve_unknown_states(self):
        for frame in self._frames.values():
            for value_id, state in frame.locals.items():
                if state is EscapeState.UNKNOWN:
                    frame.NoEscape(value_id)

    def finalize(self) -> MIRAnalyzerResult:
        self._resolve_equalities()
        self._resolve_unknown_states()

        frames = MappingProxyType(
            {
                func_id: FrameResult(
                    locals=MappingProxyType(frame.locals.copy()),
                    returned=frozenset(frame.returned),
                )
                for func_id, frame in self._frames.items()
            }
        )

        return MIRAnalyzerResult(escape=EscapeResult(frames=frames))
