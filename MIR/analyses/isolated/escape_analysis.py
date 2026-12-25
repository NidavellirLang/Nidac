from types import MappingProxyType

from .escape_keys import Frame, EscapeEquality
from language.states.escape import EscapeState
from language.magics import MagicKind
from language.types import *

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
        # Variable definition id -> receiver expression of the bound
        # method stored in it. A VariableMIR load of a bound ref carries
        # only its type (self_type, no receiver value), so calls through
        # a variable resolve ``self`` here, at the definition site.
        self._bound_receivers: dict[int, ExprMIR] = {}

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
        # A bound method value is a distinct value from both its
        # receiver and its method: ``target`` here is the method id,
        # never an identity to link equalities against.
        if isinstance(node, (FieldAccessMIR, BoundMethodMIR)):
            return None

        if hasattr(node, "target"):
            assert isinstance(node.target, int)
            return node.target

        if hasattr(node, "id"):
            assert isinstance(node.id, int)
            return node.id

        return None

    def _resolve_bound_receiver(self, value):
        if isinstance(value, BoundMethodMIR):
            return value.receiver

        if isinstance(value, VariableMIR) and isinstance(
            value.type, BoundFunctionRefType
        ):
            return self._bound_receivers.get(value.target)

        return None

    def _record_bound_definition(self, target_id, value):
        if target_id is None:
            return

        receiver = self._resolve_bound_receiver(value)

        if receiver is not None:
            self._bound_receivers[target_id] = receiver
        else:
            # Rebinding to a non-bound (or unknown-receiver) value:
            # any previously recorded receiver no longer applies.
            self._bound_receivers.pop(target_id, None)

    def _bound_value_receiver_id(self, value):
        receiver = self._resolve_bound_receiver(value)

        if receiver is None:
            return None

        return self._get_id(receiver)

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

        self._record_bound_definition(target_id, node.value)
        self._current_frame.Unknown(target_id)

    def visit_DeclareOnlyMIR(self, node):
        self._current_frame.Unknown(node.target)

    def visit_GlobalDeclareMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._get_id(node.value)

        if value_id is not None:
            self._add_equality(target_id, value_id)

        self._record_bound_definition(target_id, node.value)
        self._current_frame.Escape(target_id)

    def visit_AssignMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._get_id(node.value)

        self._record_bound_definition(target_id, node.value)
        self._current_frame.Unknown(target_id)

        if value_id is not None:
            self._add_equality(target_id, value_id)

    def visit_GlobalAssignMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._get_id(node.value)

        self._record_bound_definition(target_id, node.value)
        self._current_frame.Escape(target_id)

        if value_id is not None:
            self._add_equality(target_id, value_id)

    def visit_FieldAssignMIR(self, node):
        value_id = self._get_id(node.value)

        if value_id is None:
            value_id = self._bound_value_receiver_id(node.value)

        if value_id is not None:
            self._current_frame.Escape(value_id)

    def visit_ReturnMIR(self, node):
        value_id = self._get_id(node.value)

        if value_id is None:
            value_id = self._bound_value_receiver_id(node.value)

        if value_id is not None:
            self._current_frame.returned.add(value_id)

    # --------------------------
    # --- Function Relations ---
    # --------------------------

    def _resolve_callee(self, callee):
        if isinstance(callee, BoundMethodMIR):
            fn = self.ctx["mir_index"].get(callee.target)

            if not isinstance(fn, FunctionMIR):
                raise LookupError(f"Function MIR not found: {callee.target}")

            return "bound_method", fn

        callee_type = callee.type

        if isinstance(callee_type, BoundFunctionRefType):
            fn = self.ctx["mir_index"].get(callee_type.function_id)

            if not isinstance(fn, FunctionMIR):
                raise LookupError(f"Function MIR not found: {callee_type.function_id}")

            return "bound_method", fn

        if isinstance(callee_type, FunctionRefType):
            fn = self.ctx["mir_index"].get(callee_type.function_id)

            if not isinstance(fn, FunctionMIR):
                raise LookupError(f"Function MIR not found: {callee_type.function_id}")

            return "function", fn

        if isinstance(callee_type, DataslotRefType):
            cls = self.ctx["mir_index"].get(callee_type.dataslot_id)

            if not isinstance(cls, ClassMIR):
                raise LookupError(f"Class MIR not found: {callee_type.dataslot_id}")

            initializer = self._get_class_initializer(cls)
            return "constructor", initializer

        raise TypeError(f"Unsupported callable type: {callee_type!r}")

    def _link_args(
        self,
        args,
        fn,
        *,
        receiver=None,
        receiver_required=False,
        skip_first_param=False,
    ):
        fn_frame = self._get_frame(fn.id)
        fn_args = fn.args

        actual_args = list(args)

        if skip_first_param and fn_args:
            # Constructor call: caller supplies no ``self`` yet (the
            # instance is created by the callee), so explicit args
            # bind to the initializer's params after ``self``.
            fn_args = fn_args[1:]

        if receiver_required:
            if receiver is not None:
                actual_args.insert(0, receiver)
            elif fn_args:
                fn_frame.Escape(fn_args[0].id)
                fn_args = fn_args[1:]

        if len(actual_args) != len(fn_args):
            raise ValueError(
                f"Argument count mismatch: expected {len(fn_args)}, "
                f"got {len(actual_args)}"
            )

        for call_arg, func_arg in zip(actual_args, fn_args):
            call_id = self._get_id(call_arg)

            if call_id is None:
                # Constants and other identity-less args (e.g. literals,
                # field loads) have nothing to link equality against.
                continue

            self._add_equality(
                call_id,
                func_arg.id,
                right_frame=fn_frame,
            )

    def visit_CallMIR(self, node):
        call_kind, fn = self._resolve_callee(node.callee)

        if fn is None:
            return

        receiver = None

        if call_kind == "bound_method":
            receiver = self._resolve_bound_receiver(node.callee)

        elif call_kind == "constructor":
            pass

        self._link_args(
            node.args,
            fn,
            receiver=receiver,
            receiver_required=call_kind == "bound_method",
            skip_first_param=call_kind == "constructor",
        )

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
