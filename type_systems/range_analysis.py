from language import BinaryOp, UnaryOp
from language.types import ClassType, FunctionRefType, IntType
from semantic.symbol_types import *
from utils.traversal import iter_children

# An interval ``(lo, hi)`` bounds a value; ``None`` is top (unbounded).
TOP = None

_ARITH_OPS = (BinaryOp.ADD, BinaryOp.SUB, BinaryOp.MUL, BinaryOp.DIV, BinaryOp.MOD)


def _union(left, right):
    if left is TOP or right is TOP:
        return TOP

    return (min(left[0], right[0]), max(left[1], right[1]))


def _trunc_div(a, b):
    quotient = abs(a) // abs(b)
    return -quotient if (a < 0) != (b < 0) else quotient


def _size(interval):
    lo, hi = interval
    signed = lo < 0

    for bits in (8, 16, 32, 64):
        if signed:
            if -(1 << (bits - 1)) <= lo and hi <= (1 << (bits - 1)) - 1:
                return bits, True
        elif hi <= (1 << bits) - 1:
            return bits, False

    return None


class RangeAnalyzer:
    """Fixpoint value-range analysis over integer symbols.

    Runs after type inference has finalized types: every still-unsized
    ``IntType`` (``bits == -1``) whose value range can be proven gets a
    concrete width/sign. Anything unbounded keeps its placeholder.
    """

    MAX_ROUNDS = 32

    def __init__(self, roots):
        self.roots = roots
        self.ranges = {}
        self.symbols = []
        self.by_id = {}
        self.calls = {}
        self.returns = {}
        self.params = {}
        self.assigns = {}

    # ------------------------------------------------------------------
    # Indexing
    # ------------------------------------------------------------------

    def run(self):
        self._index()
        self._fixpoint()
        self._apply()

    def _index(self):
        seen = set()

        def walk(sym, fn=None):
            if id(sym) in seen:
                return
            seen.add(id(sym))
            self.symbols.append(sym)

            if sym.node_id is not None:
                self.by_id[sym.node_id] = sym

            if isinstance(sym, FunctionSymbol):
                fn = sym
                for index, arg in enumerate(sym.args):
                    self.params[arg.node_id] = (sym.node_id, index)

            elif isinstance(sym, CallSymbol):
                callee = self._resolve_function(sym)
                if callee is not None:
                    self.calls.setdefault(callee.node_id, []).append(sym)

            elif isinstance(sym, ReturnSymbol):
                if fn is not None:
                    self.returns.setdefault(fn.node_id, []).append(sym)

            for _field, child in iter_children(sym):
                items = child if isinstance(child, list) else [child]
                for item in items:
                    walk(item, fn)

        for root in self.roots:
            walk(root)

        for sym in self.symbols:
            if isinstance(sym, AssignSymbol) and sym.value is not None:
                decl = self._assigned_decl(sym)

                if decl is not None:
                    self.assigns.setdefault(decl.node_id, []).append(sym.value)

    def _assigned_decl(self, sym):
        if sym.declared is not None:
            return sym.declared

        target = sym.target

        if not isinstance(target, FieldAccessSymbol):
            return None

        receiver_type = target.target.type

        if not isinstance(receiver_type, ClassType):
            return None

        cls = self.by_id.get(receiver_type.ref.class_id)

        if not isinstance(cls, ClassSymbol):
            return None

        return cls.fields.get(target.access.name)

    def _resolve_function(self, call):
        lk = call.lookup
        seen = set()

        while lk is not None and id(lk) not in seen:
            seen.add(id(lk))

            if isinstance(lk, FunctionSymbol):
                return lk

            if isinstance(lk, DeclareSymbol):
                lk = lk.value
            elif isinstance(lk, VariableSymbol):
                lk = lk.lookup
            else:
                return None

        return None

    # ------------------------------------------------------------------
    # Fixpoint
    # ------------------------------------------------------------------

    def _fixpoint(self):
        for _round in range(self.MAX_ROUNDS):
            changed = set()

            for sym in self.symbols:
                if not isinstance(sym.type, IntType) and not isinstance(
                    sym, FunctionSymbol
                ):
                    continue

                new = self._range_of(sym, set())

                if self.ranges.get(sym.node_id, TOP) != new:
                    self.ranges[sym.node_id] = new
                    changed.add(sym.node_id)

            if not changed:
                return

        # Still moving after the budget: widen whatever is left to top.
        for node_id in changed:
            self.ranges[node_id] = TOP

    def _range_of(self, sym, visiting):
        if sym is None:
            return TOP

        node_id = sym.node_id

        if node_id in visiting:
            return self.ranges.get(node_id, TOP)

        visiting = visiting | {node_id}

        if isinstance(sym, NumberSymbol):
            if isinstance(sym.value, int) and not isinstance(sym.value, bool):
                return (sym.value, sym.value)
            return TOP

        if isinstance(sym, VariableSymbol):
            return self._range_of(sym.lookup, visiting)

        if isinstance(sym, DeclareSymbol):
            return self._decl_range(sym, visiting)

        if isinstance(sym, AssignSymbol):
            return self._range_of(sym.value, visiting)

        if isinstance(sym, BinaryOpSymbol):
            return self._binary_range(sym, visiting)

        if isinstance(sym, UnaryOpSymbol):
            return self._unary_range(sym, visiting)

        if isinstance(sym, CallSymbol):
            return self._call_range(sym, visiting)

        if isinstance(sym, ReturnSymbol):
            return self._range_of(sym.value, visiting)

        if isinstance(sym, FunctionSymbol):
            return self._function_range(sym, visiting)

        return TOP

    def _decl_range(self, sym, visiting):
        parts = []

        if sym.value is not None:
            parts.append(self._range_of(sym.value, visiting))

        for value in self.assigns.get(sym.node_id, ()):
            parts.append(self._range_of(value, visiting))

        if sym.node_id in self.params:
            fn_id, index = self.params[sym.node_id]

            for call in self.calls.get(fn_id, ()):
                if index < len(call.arguments):
                    parts.append(self._range_of(call.arguments[index], visiting))

        if not parts:
            return TOP

        result = parts[0]
        for part in parts[1:]:
            result = _union(result, part)
        return result

    def _binary_range(self, sym, visiting):
        if sym.op not in _ARITH_OPS:
            return TOP

        left = self._range_of(sym.left, visiting)
        right = self._range_of(sym.right, visiting)

        if left is TOP or right is TOP:
            return TOP

        if sym.op == BinaryOp.ADD:
            return (left[0] + right[0], left[1] + right[1])

        if sym.op == BinaryOp.SUB:
            return (left[0] - right[1], left[1] - right[0])

        if sym.op == BinaryOp.MUL:
            products = (
                left[0] * right[0],
                left[0] * right[1],
                left[1] * right[0],
                left[1] * right[1],
            )
            return (min(products), max(products))

        if sym.op == BinaryOp.DIV:
            if right[0] <= 0 <= right[1]:
                return TOP

            quotients = (
                _trunc_div(left[0], right[0]),
                _trunc_div(left[0], right[1]),
                _trunc_div(left[1], right[0]),
                _trunc_div(left[1], right[1]),
            )
            return (min(quotients), max(quotients))

        if sym.op == BinaryOp.MOD:
            if right[0] <= 0 <= right[1]:
                return TOP

            bound = max(abs(right[0]), abs(right[1])) - 1
            return (-bound, bound)

        return TOP

    def _unary_range(self, sym, visiting):
        operand = self._range_of(sym.right, visiting)

        if operand is TOP:
            return TOP

        if sym.op == UnaryOp.NEG:
            return (-operand[1], -operand[0])

        if sym.op == UnaryOp.POS:
            return operand

        return TOP

    def _function_range(self, sym, visiting):
        result = TOP
        started = False

        for ret in self.returns.get(sym.node_id, ()):
            if ret.value is None:
                continue

            value = self._range_of(ret.value, visiting)
            result = value if not started else _union(result, value)
            started = True

        return result if started else TOP

    def _call_range(self, sym, visiting):
        callee = self._resolve_function(sym)

        if callee is None:
            return TOP

        return self._range_of(callee, visiting)

    # ------------------------------------------------------------------
    # Apply
    # ------------------------------------------------------------------

    def _sized(self, current, interval):
        if not isinstance(current, IntType) or current.bits != -1:
            return current

        if interval is TOP:
            return current

        sized = _size(interval)

        if sized is None:
            return current

        # Resize in place: the same instance is shared with class snapshots
        # and other symbols bound to it during solving.
        current.bits, current.signed = sized
        return current

    def _apply(self):
        by_instance = {}

        for sym in self.symbols:
            if isinstance(sym.type, IntType):
                by_instance.setdefault(id(sym.type), []).append(sym)

        for sharers in by_instance.values():
            if sharers[0].type.bits != -1:
                continue

            interval = TOP
            started = False

            for sym in sharers:
                value = self.ranges.get(sym.node_id, TOP)
                interval = value if not started else _union(interval, value)
                started = True

                if interval is TOP:
                    break

            self._sized(sharers[0].type, interval)
        for sym in self.symbols:
            if isinstance(sym, FunctionSymbol) and isinstance(
                sym.type, FunctionRefType
            ):
                sym.type = FunctionRefType(
                    return_type=self._sized(
                        sym.type.return_type, self.ranges.get(sym.node_id, TOP)
                    ),
                    args_type=[
                        self._sized(arg_type, self.ranges.get(arg.node_id, TOP))
                        for arg, arg_type in zip(sym.args, sym.type.args_type)
                    ],
                    is_user_defined=sym.type.is_user_defined,
                    ptr=sym.type.ptr,
                    function_id=sym.type.function_id,
                )
            elif isinstance(sym.type, IntType):
                sym.type = self._sized(sym.type, self.ranges.get(sym.node_id, TOP))
