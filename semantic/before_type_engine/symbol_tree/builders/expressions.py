from AST.base import *
from utils.errors import *

from ....symbol_types import *
from language import IntrinsicRegistry
from ...helpers import v_args
from .base import BaseBuilder


class ExpressionBuilder(BaseBuilder):
    namespace = BaseBuilder
    targets = (ExprAST,)

    def __init__(self, ctx):
        super().__init__(ctx)
        self._pending_call_args = []

    def on_end(self):
        self._flush_call_args(force=True)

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

    # HELPERS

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

        return lk

    # visitors

    def visit_NumberAST(self, node):
        return self.create(
            NumberSymbol,
            node,
            value=node.value,
        )

    def visit_IdentifierAST(self, node):
        return self.create(
            IdentifierSymbol,
            node,
            name=node.name,
        )

    def visit_StringAST(self, node):
        return self.create(
            StringSymbol,
            node,
            value=node.value,
        )

    def visit_BooleanAST(self, node):
        return self.create(
            BooleanSymbol,
            node,
            value=node.value,
        )

    def visit_VariableAST(self, node):
        if node.name in IntrinsicRegistry:
            return self.create(
                IntrinsicVarSymbol,
                node,
                name=node.name,
                Intrinsic=IntrinsicRegistry[node.name],
            )

        lk = self.get_variable_target(node)

        return self.create(
            VariableSymbol,
            node,
            name=node.name,
            lookup=lk,
        )

    @v_args(childs=True)
    def visit_BinaryOpAST(self, node, childs):
        op = node.op
        return self.create(BinaryOpSymbol, node, op=op, **childs)

    @v_args(childs=True)
    def visit_UnaryOpAST(self, node, childs):
        op = node.op
        return self.create(UnaryOpSymbol, node, op=op, **childs)

    def _check_intrinsic(self, function_target):
        if not isinstance(function_target, IdentifierAST):
            return False

        return function_target.name in IntrinsicRegistry

    def _link_call_args(self, args, target_fn, call_line):
        target_len = len(target_fn.args)
        if len(args) != target_len:
            raise NidavellirTypeError(
                f"Function '{target_fn.name.name}' expects {target_len} arguments, got {len(args)}",
                call_line,
            )

        for i, arg in enumerate(args):
            target_fn.args[i].uses.append(arg)

    def _get_call_target(self, name):
        # normal call
        lk = self.symbol_table.lookup_func_name(name)
        if lk is None:
            lk = self.symbol_table.lookup_assignment_name(name)

        return lk

    @v_args(childs=True)
    def visit_CallAST(self, node, childs):
        self._flush_call_args()

        if isinstance(node.target, VariableAST):
            variablesym = childs["target"]
            if isinstance(variablesym, IntrinsicVarSymbol):
                return self.create(IntrinsicCallSymbol, node, **childs)

            name = node.target.name
            lk = self._get_call_target(name)

            symbol = self.create(
                CallSymbol,
                node,
                lookup=lk,
                **childs,
            )

            # Only a known function can be linked arg -> param here. A
            # variable target's signature is unknown until the type engine
            # resolves it, so linking is deferred to there.
            if isinstance(lk, FunctionSymbol):
                if lk.name is None:
                    self._pending_call_args.append((childs.arguments, lk, node.line))
                else:
                    self._link_call_args(childs.arguments, lk, node.line)

            if lk is not None:
                lk.uses.append(symbol)

            return symbol

        elif isinstance(node.target, FieldAccessAST):
            return self.create(
                CallSymbol,
                node,
                **childs,
            )
        else:
            raise Exception(node)

    @v_args(childs=True)
    def visit_FieldAccessAST(self, node, childs):
        return self.create(FieldAccessSymbol, node, **childs)
