from types import MappingProxyType

from .escape_keys import Frame, EscapeEquality
from language.states.escape import EscapeState
from language.magics import MagicKind
from language.types import *

from ...mirs import *
from ...result import EscapeResult, MIRAnalyzerResult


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
        # Expression nodes without a symbol id (constants, call results,
        # loads) get synthetic negative ids so sinks can link them like
        # variables; keyed by ``id(node)`` for this analysis run.
        self._expr_ids: dict[int, int] = {}
        self._next_expr_id = -1

    @property
    def _current_frame(self) -> Frame:
        return self._frame_stack[-1]

    def _get_frame(self, func_id) -> Frame:
        frame = self._frames.get(func_id)

        if frame is None:
            frame = Frame(func_id)
            self._frames[func_id] = frame

        return frame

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

    def _expr_id(self, node):
        key = id(node)
        synth = self._expr_ids.get(key)

        if synth is None:
            synth = self._next_expr_id
            self._next_expr_id -= 1
            self._expr_ids[key] = synth
            self._current_frame.Unknown(synth)

        return synth

    def _value_id(self, node):
        """Identity of the value ``node`` produces: the variable id for
        loads, a synthetic id for everything else (constants, call and
        load results, created objects)."""

        if node is None:
            return None

        if isinstance(node, VariableMIR):
            return node.target

        if isinstance(node, ParamMIR):
            return node.id

        return self._expr_id(node)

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

        return self._value_id(receiver)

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
        value_id = self._value_id(node.value)

        self._add_equality(target_id, value_id)

        self._record_bound_definition(target_id, node.value)
        self._current_frame.Unknown(target_id)

    def visit_DeclareOnlyMIR(self, node):
        self._current_frame.Unknown(node.target)

    def visit_GlobalDeclareMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._value_id(node.value)

        self._add_equality(target_id, value_id)

        self._record_bound_definition(target_id, node.value)
        self._current_frame.Escape(target_id)

    def visit_AssignMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._value_id(node.value)

        self._record_bound_definition(target_id, node.value)
        self._current_frame.Unknown(target_id)

        self._add_equality(target_id, value_id)

    def visit_GlobalAssignMIR(self, node):
        target_id = self._get_id(node)
        value_id = self._value_id(node.value)

        self._record_bound_definition(target_id, node.value)
        self._current_frame.Escape(target_id)

        self._add_equality(target_id, value_id)

    def visit_FieldAssignMIR(self, node):
        self._current_frame.Escape(self._value_id(node.value))

        receiver_id = self._bound_value_receiver_id(node.value)

        if receiver_id is not None:
            self._current_frame.Escape(receiver_id)

    def visit_ReturnMIR(self, node):
        self._current_frame.returned.add(self._value_id(node.value))

        receiver_id = self._bound_value_receiver_id(node.value)

        if receiver_id is not None:
            self._current_frame.returned.add(receiver_id)

    # ------------------
    # --- Expressions ---
    # ------------------

    def visit_ConstantMIR(self, node):
        self._current_frame.Unknown(self._expr_id(node))

    def visit_BinaryOpMIR(self, node):
        self._current_frame.Unknown(self._expr_id(node))

    def visit_FieldAccessMIR(self, node):
        synth = self._expr_id(node)
        receiver_id = self._value_id(node.target)

        if receiver_id != synth:
            self._add_equality(synth, receiver_id)

    def visit_BoundMethodMIR(self, node):
        self._current_frame.Unknown(self._expr_id(node))

    def visit_BoundBoxCreate(self, node):
        synth = self._expr_id(node)

        if node.receiver != synth:
            self._add_equality(synth, node.receiver)

    def visit_BoundBoxGetReceiver(self, node):
        synth = self._expr_id(node)

        if node.bound_box != synth:
            self._add_equality(synth, node.bound_box)

    def visit_BoundBoxGetMethod(self, node):
        self._current_frame.Unknown(self._expr_id(node))

    def visit_BoundCallMIR(self, node):
        self._current_frame.Unknown(self._expr_id(node))

    def visit_DataslotCreateMIR(self, node):
        self._current_frame.Unknown(self._expr_id(node))

    def visit_AllocMIR(self, node):
        self._current_frame.Unknown(self._expr_id(node))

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
            # Post-lowering: mir_index[class_id] is the first
            # initializer ClassLoweringPass created for the class; its
            # params already exclude `self`.
            fn = self.ctx["mir_index"].get(callee_type.dataslot_id)

            if not isinstance(fn, FunctionMIR):
                raise LookupError(
                    f"Constructor MIR not found: {callee_type.dataslot_id}"
                )

            return "constructor", fn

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
            self._add_equality(
                self._value_id(call_arg),
                func_arg.id,
                right_frame=fn_frame,
            )

    def visit_CallMIR(self, node):
        self._current_frame.Unknown(self._expr_id(node))

        call_kind, fn = self._resolve_callee(node.callee)

        if fn is None:
            return

        receiver = None

        if call_kind == "bound_method":
            receiver = self._resolve_bound_receiver(node.callee)

        # A call already rewritten by BoundMethodsPass carries its
        # receiver as the first explicit arg; don't insert or skip it
        # again -- plain zip linking binds it to the self param.
        rewritten_bound = isinstance(node.callee, BoundBoxGetMethod)

        self._link_args(
            node.args,
            fn,
            receiver=receiver,
            receiver_required=call_kind == "bound_method" and not rewritten_bound,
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

            self._current_frame.update(self._value_id(arg), state)

    def visit_IntrinsicCallMIR(self, node):
        assert node.intrinsic is not None
        self._current_frame.Unknown(self._expr_id(node))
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

    def _resolve_returned(self):
        # Returned-ness flows along equalities like escape state does:
        # returning a variable also returns the value it was linked
        # from (e.g. the constant behind `x = 10; return x`). Only
        # within a frame, though: a param returned to its caller does
        # not make the caller's argument "returned" in the caller.
        changed = True

        while changed:
            changed = False

            for equality in self._equalities:
                if equality.left_frame is not equality.right_frame:
                    continue

                pairs = (
                    (
                        equality.left_frame,
                        equality.left_id,
                        equality.right_frame,
                        equality.right_id,
                    ),
                    (
                        equality.right_frame,
                        equality.right_id,
                        equality.left_frame,
                        equality.left_id,
                    ),
                )

                for from_frame, from_id, to_frame, to_id in pairs:
                    if (
                        from_id in from_frame.returned
                        and to_id not in to_frame.returned
                    ):
                        to_frame.returned.add(to_id)
                        changed = True

    def _resolve_unknown_states(self):
        for frame in self._frames.values():
            for value_id, state in frame.locals.items():
                if state is EscapeState.UNKNOWN:
                    frame.NoEscape(value_id)

    def finalize(self) -> MIRAnalyzerResult:
        self._resolve_equalities()
        self._resolve_returned()
        self._resolve_unknown_states()

        # Flatten every frame into plain id sets; RISKED_UNKNOWN counts
        # as escaped (conservative for allocation decisions).
        escaped = frozenset(
            value_id
            for frame in self._frames.values()
            for value_id, state in frame.locals.items()
            if state is EscapeState.ESCAPES or state is EscapeState.RISKED_UNKNOWN
        )
        returned = (
            frozenset().union(*(frame.returned for frame in self._frames.values()))
            if self._frames
            else frozenset()
        )
        expr_ids = MappingProxyType(
            {
                node_key: synth
                for node_key, synth in self._expr_ids.items()
                if any(synth in frame.locals for frame in self._frames.values())
            }
        )

        return MIRAnalyzerResult(
            escape=EscapeResult(escaped=escaped, returned=returned, expr_ids=expr_ids)
        )
