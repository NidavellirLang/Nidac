from types import MappingProxyType

from language import BinaryOp, UnaryOp
from language.types import ClassType, IntType
from semantic.symbol_types import *

from ...result import UNDEFINED_RANGE, RangeResult, TypeAnalyzerResult


class _UnsupportedCallSim(Exception):
    pass


class RangeFlowAnalyzer:
    """Range flow analysis over semantic symbols.

    Handlers record assignment actions in program order; ``finalize``
    replays them to a fixpoint. Each replay round resets the
    current-value flow state (latest assigned value per declaration),
    so a reassignment kills the previous value instead of leaking it
    into later reads. Accumulated ``_ranges`` carry over between
    rounds (call sites, returns, parameters), which is what makes
    forward references and recursion settle.
    """

    MAX_ROUNDS = 32
    MAX_CALL_DEPTH = 16
    VALUE_LIMIT = 1 << 64

    _ARITH_OPS = (BinaryOp.ADD, BinaryOp.SUB, BinaryOp.MUL, BinaryOp.DIV, BinaryOp.MOD)

    def __init__(self, ctx):
        self.ctx = ctx
        self._reset()

    def _reset(self):
        self._ranges = {}  # sym_id -> accumulated values: list[int | float]
        self._current_value = {}  # sym_id -> latest assigned values (snapshot)
        self._point_ranges = {}  # assign value node_id -> values at that point
        self._actions = []  # (target_id, value symbol) in program order

    def on_start(self):
        self._reset()

    # ---------------- recording (single walk) ----------------

    def _id_of(self, node):
        if hasattr(node, "declared") and node.declared is not None:
            return node.declared.node_id

        return node.node_id

    def _record_assign(self, target_id, value):
        if value is not None:
            self._actions.append((target_id, value))

    def visit_DeclareSymbol(self, node):
        self._assign(node)

    def visit_GlobalDeclareSymbol(self, node):
        self._assign(node)

    def visit_AssignSymbol(self, node: AssignSymbol):
        self._assign(node)

    def visit_GlobalAssignSymbol(self, node):
        self._assign(node)

    def _assign(self, node):
        if not isinstance(node.type, IntType):
            return

        target_id = self._id_of(node)

        if isinstance(node, (AssignSymbol, GlobalAssignSymbol)) and isinstance(
            node.target, FieldAccessSymbol
        ):
            field_decl = self._field_declared(node.target)
            if field_decl is not None:
                target_id = field_decl.node_id

        self._record_assign(target_id, node.value)

    def visit_CallSymbol(self, node):
        self._record_assign(node.node_id, node)

    # ---------------- expression ranges ----------------

    def _expr_range_of(self, value):
        if value is None:
            return []

        range_prc = getattr(self, f"_range_{type(value).__name__}", None)

        if range_prc is None:
            return []

        return range_prc(value)

    def _range_NumberSymbol(self, node):
        if isinstance(node.value, int) and not isinstance(node.value, bool):
            return [node.value]

        return []

    def _range_VariableSymbol(self, node):
        lk = node.lookup

        if lk is None or lk.node_id is None:
            return []

        current = self._current_value.get(lk.node_id)

        if current is not None:
            return list(current)

        return list(self._ranges.get(lk.node_id, []))

    def _range_BinaryOpSymbol(self, node):
        if node.op not in self._ARITH_OPS:
            return []

        left = self._expr_range_of(node.left)
        right = self._expr_range_of(node.right)

        values = []
        for lhs in left:
            for rhs in right:
                if node.op in (BinaryOp.DIV, BinaryOp.MOD) and rhs == 0:
                    continue
                values.append(self._calculate(node.op, lhs, rhs))

        return values

    def _range_UnaryOpSymbol(self, node):
        if node.op is UnaryOp.NEG:
            return [-v for v in self._expr_range_of(node.right)]
        if node.op is UnaryOp.POS:
            return list(self._expr_range_of(node.right))

        return []

    def _range_CallSymbol(self, node):
        callee = self._resolve_function(node)

        if callee is None:
            return []

        arg_values = [self._expr_range_of(arg) for arg in node.arguments]

        result = self._eval_call(callee, arg_values, self._current_value, depth=1)
        self._point_ranges[node.node_id] = result

        return result

    def _range_FieldAccessSymbol(self, node):
        decl = self._field_declared(node)

        if decl is None:
            return []

        return list(self._ranges.get(decl.node_id, []))

    # ---------------- per-call evaluation ----------------
    #
    # Each call site is evaluated on its own: the callee body runs in
    # a fresh environment seeded with this call's argument ranges, so
    # values from other call sites never leak into the result. Global
    # writes are propagated back to the caller environment.

    def _eval_call(self, callee, arg_values, caller_env, depth):
        if depth > self.MAX_CALL_DEPTH:
            return []

        env = {}

        for param, values in zip(callee.args, arg_values):
            env[param.node_id] = list(values)
            self._add_range(param.node_id, values)

        global_ids = [gid for gid in caller_env if self._is_global_decl(gid)]

        for gid in global_ids:
            env[gid] = list(caller_env[gid])

        try:
            _fallthrough, returns = self._exec_suite(callee.body, env, depth)
        except _UnsupportedCallSim:
            return []

        for gid in global_ids:
            if gid in env:
                caller_env[gid] = env[gid]

        result = []
        for value in returns:
            if value not in result:
                result.append(value)

        return result

    def _is_global_decl(self, value_id):
        table = self.ctx.get("symbol_table") if isinstance(self.ctx, dict) else None

        if table is None:
            return False

        return isinstance(table.lookup_symbol_id(value_id), GlobalDeclareSymbol)

    def _exec_suite(self, stmts, env, depth):
        """Returns (fallthrough env or None, collected return values)."""
        collected = []

        for stmt in stmts:
            env, returns = self._exec_stmt(stmt, env, depth)
            collected.extend(returns)

            if env is None:
                return None, collected

        return env, collected

    def _exec_stmt(self, stmt, env, depth):
        if isinstance(stmt, (DeclareSymbol, GlobalDeclareSymbol)):
            if stmt.value is not None:
                env[stmt.node_id] = self._eval_expr(stmt.value, env, depth)
            return env, []

        if isinstance(stmt, (AssignSymbol, GlobalAssignSymbol)):
            target_id = self._id_of(stmt)

            if isinstance(stmt.target, FieldAccessSymbol):
                decl = self._field_declared(stmt.target)
                if decl is not None:
                    target_id = decl.node_id

            env[target_id] = self._eval_expr(stmt.value, env, depth)
            return env, []

        if isinstance(stmt, ReturnSymbol):
            return None, self._eval_expr(stmt.value, env, depth)

        if isinstance(stmt, IfSymbol):
            return self._exec_if(stmt, env, depth)

        if isinstance(stmt, WhileSymbol):
            return self._exec_while(stmt, env, depth)

        if isinstance(stmt, CallSymbol):
            self._eval_expr(stmt, env, depth)
            return env, []

        if isinstance(stmt, (BreakSymbol, ContinueSymbol)):
            raise _UnsupportedCallSim(type(stmt).__name__)

        return env, []

    def _exec_if(self, stmt, env, depth):
        branches = [(stmt.cond, stmt.body)]
        branches.extend((elif_.cond, elif_.body) for elif_ in stmt.elifs)
        branches.append((None, stmt.elses.body if stmt.elses is not None else []))

        fallthroughs = []
        returned = []

        for _cond, body in branches:
            branch_env = dict(env)
            fall_env, ret = self._exec_suite(body, branch_env, depth)
            returned.extend(ret)

            if fall_env is not None:
                fallthroughs.append(fall_env)

        if not fallthroughs:
            return None, returned

        joined = self._join_envs(fallthroughs)

        for merge in stmt.merges:
            self._exec_stmt(merge.merge_sym, joined, depth)

        env.clear()
        env.update(joined)

        return env, returned

    def _exec_while(self, stmt, env, depth):
        head = dict(env)
        collected = []

        for _round in range(self.MAX_ROUNDS):
            body_env = dict(head)
            fall_env, ret = self._exec_suite(stmt.body, body_env, depth)
            collected.extend(ret)

            if fall_env is None:
                return None, collected

            joined = self._join_envs([head, fall_env])

            if joined == head:
                env.clear()
                env.update(joined)
                return env, collected

            head = joined
            self._widen_overflow_env(head)

        env.clear()
        env.update(head)

        return env, collected

    def _widen_overflow_env(self, env):
        for value_id, values in env.items():
            if any(abs(v) > self.VALUE_LIMIT for v in values):
                env[value_id] = []

    @staticmethod
    def _join_envs(envs):
        joined = {}

        for env in envs:
            for value_id, values in env.items():
                current = joined.setdefault(value_id, [])

                for value in values:
                    if value not in current:
                        current.append(value)

        return joined

    def _eval_expr(self, value, env, depth):
        if value is None:
            return []

        if isinstance(value, NumberSymbol):
            return self._range_NumberSymbol(value)

        if isinstance(value, VariableSymbol):
            if value.lookup is None or value.lookup.node_id is None:
                return []

            current = env.get(value.lookup.node_id)

            if current is not None:
                return list(current)

            return list(self._ranges.get(value.lookup.node_id, []))

        if isinstance(value, BinaryOpSymbol):
            if value.op not in self._ARITH_OPS:
                return []

            left = self._eval_expr(value.left, env, depth)
            right = self._eval_expr(value.right, env, depth)

            values = []
            for lhs in left:
                for rhs in right:
                    if value.op in (BinaryOp.DIV, BinaryOp.MOD) and rhs == 0:
                        continue
                    values.append(self._calculate(value.op, lhs, rhs))

            return values

        if isinstance(value, UnaryOpSymbol):
            operand = self._eval_expr(value.right, env, depth)

            if value.op is UnaryOp.NEG:
                return [-v for v in operand]
            if value.op is UnaryOp.POS:
                return list(operand)

            return []

        if isinstance(value, CallSymbol):
            callee = self._resolve_function(value)

            if callee is None:
                return []

            arg_values = [self._eval_expr(arg, env, depth) for arg in value.arguments]

            return self._eval_call(callee, arg_values, env, depth + 1)

        if isinstance(value, FieldAccessSymbol):
            return self._range_FieldAccessSymbol(value)

        return []

    @staticmethod
    def _calculate(op, lhs, rhs):
        if op is BinaryOp.ADD:
            return lhs + rhs
        if op is BinaryOp.SUB:
            return lhs - rhs
        if op is BinaryOp.MUL:
            return lhs * rhs
        if op is BinaryOp.DIV:
            quotient = abs(lhs) // abs(rhs)
            return -quotient if (lhs < 0) != (rhs < 0) else quotient
        if op is BinaryOp.MOD:
            return lhs % rhs

        raise NotImplementedError(f"Unsupported binary operator: {op}")

    def _field_declared(self, access):
        receiver_type = getattr(access.target, "type", None)

        if not isinstance(receiver_type, ClassType):
            return None

        cls = self.ctx["symbol_table"].lookup_symbol_id(receiver_type.ref.class_id)

        if not isinstance(cls, ClassSymbol):
            return None

        return cls.fields.get(access.access.name)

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

    # ---------------- storage ----------------

    def _add_range(self, id, values) -> bool:
        current = self._ranges.setdefault(id, [])
        changed = False

        for value in values:
            if value not in current:
                current.append(value)
                changed = True

        return changed

    def query(self, lk):
        return list(self._ranges.get(lk.node_id, []))

    # ---------------- fixpoint ----------------

    def _replay(self) -> set[int]:
        """One flow-sensitive pass over the recorded actions.

        ``_current_value`` is reset (kill semantics); ``_ranges``
        accumulated from earlier rounds stay visible through variable
        reads, which is how calls/returns/params settle.
        """
        self._current_value = {}
        self._point_ranges = {}
        changed: set[int] = set()

        for target_id, value in self._actions:
            values = self._expr_range_of(value)
            self._point_ranges[value.node_id] = values
            self._current_value[target_id] = list(values)

            if self._add_range(target_id, values):
                changed.add(target_id)

        return changed

    def _run_fixpoint(self):
        changed: set[int] = set()

        for _round in range(self.MAX_ROUNDS):
            changed = self._replay()

            if not changed:
                return

        # Still moving after the budget: widen whatever is left.
        for target_id in changed:
            self._ranges[target_id] = []
            self._point_ranges = {
                pid: vals
                for pid, vals in self._point_ranges.items()
                if not any(
                    target_id == tid for tid, val in self._actions if val.node_id == pid
                )
            }

    def finalize(self):
        self._run_fixpoint()

        ranges = {}

        for source in (self._ranges, self._point_ranges):
            for node_id, values in source.items():
                ints = [
                    v for v in values if isinstance(v, int) and not isinstance(v, bool)
                ]
                ranges[node_id] = (min(ints), max(ints)) if ints else UNDEFINED_RANGE

        assert 0, TypeAnalyzerResult(range=RangeResult(ranges=MappingProxyType(ranges)))
