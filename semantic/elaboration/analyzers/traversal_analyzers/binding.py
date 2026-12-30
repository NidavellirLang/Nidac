from AST.base import *
from utils.errors import *

from ....symbol_types import *
from ...helpers import v_args
from ...symbol_tree.builders.base import BaseBuilder


class BindingAnalyzer(BaseBuilder):
    """Binds name uses to their definitions after the builders ran.

    Builders only create symbols and register definitions in scopes.
    Resolving a use — variable lookup, call target, argument-to-param
    linking and ``uses`` bookkeeping — happens here. Registration order
    (builders, then analyzers) guarantees the builder handler for a node
    has already created its symbol when this handler runs.
    """

    targets = (VariableAST, CallAST, AssignAST)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._pending_call_args = []

    def on_end(self):
        self._flush_call_args(force=True)

    def _symbol(self, node):
        return self.symbol_table.lookup_symbol_id(self.get_id(node))

    def _flush_call_args(self, force=False):
        pending = self._pending_call_args
        self._pending_call_args = []

        for args, target_fn, call_line in pending:
            # ``name`` is filled only once the function itself is built;
            # self/mutual calls reach here before that.
            if force or target_fn.name is not None:
                self._link_call_args(args, target_fn, call_line)
            else:
                self._pending_call_args.append((args, target_fn, call_line))

    def _link_call_args(self, args, target_fn, call_line):
        target_len = len(target_fn.args)
        if len(args) != target_len:
            raise NidavellirTypeError(
                f"Function '{target_fn.name.name}' expects {target_len} arguments, got {len(args)}",
                call_line,
            )

        for i, arg in enumerate(args):
            target_fn.args[i].uses.append(arg)

    def get_variable_target(self, variable):
        variable_name = variable.name

        lk = self.symbol_table.lookup_assignment_name(variable_name)

        if lk is None:
            lk = self.symbol_table.lookup_func_name(variable_name)

        if lk is None:
            lk = self.symbol_table.lookup_class_name(variable_name)

        if lk is None:
            raise NidavellirNameError(
                f"Name '{variable_name}' not found",
                variable.line,
            )

        if isinstance(lk, UnavailableSymbol):
            raise NidavellirNameError(
                lk.why,
                variable.line,
            )

        return lk

    def _get_call_target(self, name):
        # normal call
        lk = self.symbol_table.lookup_func_name(name)
        if lk is None:
            lk = self.symbol_table.lookup_assignment_name(name)

        return lk

    def visit_VariableAST(self, node):
        symbol = self._symbol(node)

        if isinstance(symbol, IntrinsicVarSymbol):
            return

        symbol.lookup = self.get_variable_target(node)

    def visit_CallAST(self, node):
        self._flush_call_args()

        symbol = self._symbol(node)

        if isinstance(symbol, IntrinsicCallSymbol):
            return

        if not isinstance(node.target, VariableAST):
            return

        name = node.target.name
        lk = self._get_call_target(name)
        symbol.lookup = lk

        # Only a known function can be linked arg -> param here. A
        # variable target's signature is unknown until the type engine
        # resolves it, so linking is deferred to there.
        if isinstance(lk, FunctionSymbol):
            if lk.name is None:
                self._pending_call_args.append((symbol.arguments, lk, node.line))
            else:
                self._link_call_args(symbol.arguments, lk, node.line)

        if lk is not None:
            lk.uses.append(symbol)

    def visit_AssignAST(self, node):
        symbol = self._symbol(node)

        if isinstance(node.target, FieldAccessAST):
            self._symbol(node.target).uses.append(symbol)
            return

        declared = getattr(symbol, "declared", None)

        if declared is not None:
            declared.uses.append(symbol)
