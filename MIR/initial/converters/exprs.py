from ...mirs import *
from utils.errors import *
from language.types import BoundFunctionRefType, Type, FieldEnabledType


class ExprWalker:
    def visit_ParameterIR(self, node):
        assert node.type is not None

        return ParamMIR(id=node.node_id, type=node.type, default=None)

    def visit_BinaryOpIR(self, node):
        assert node.type is not None

        return BinaryOpMIR(
            left=self.lower_expr(node.left),
            op=node.op,
            right=self.lower_expr(node.right),
        )

    def visit_VariableIR(self, node):
        assert node.type is not None

        # Legacy HIR shape for a bound ref: the method name plus an
        # explicit receiver expression. Keep the receiver instead of
        # resolving the name as a plain variable (which would drop it).
        if node.receiver is not None and isinstance(node.type, BoundFunctionRefType):
            return BoundMethodMIR(
                receiver=self.lower_expr(node.receiver),
                target=node.type.function_id,
                type=node.type,
            )

        sym = self.get_symbol(node)
        lookup = sym.lookup
        assert lookup is not None

        return VariableMIR(target=lookup.node_id, type=node.type)

    def visit_CallIR(self, node):
        assert node.type is not None

        return CallMIR(
            callee=self.lower_expr(node.target),
            args=[self.lower_expr(arg) for arg in node.args],
        )

    def _get_accessible_fields(self, type: FieldEnabledType):
        sym = self.symbol_table.lookup_symbol_id(type.ref.class_id)
        assert sym is not None

        return (
            sym.fields
            | sym.methods
            | {magic.name.name: magic for magic in sym.magics.values()}
        )

    def _get_id_from_sym(self, sym):
        assert sym.node_id is not None
        return sym.node_id

    def visit_FieldAccessIR(self, node):
        target = self.lower_expr(node.target)
        assert isinstance(target.type, FieldEnabledType)

        fields = self._get_accessible_fields(target.type)
        assert node.access in fields

        if isinstance(node.type, BoundFunctionRefType):
            return BoundMethodMIR(
                receiver=target,
                target=self._get_id_from_sym(fields[node.access]),
                type=node.type,
            )

        return FieldAccessMIR(
            target=target,
            access=self._get_id_from_sym(fields[node.access]),
            type=node.type,
        )

    # constants

    def constant(self, node):
        assert node.type is not None

        return ConstantMIR(value=node.value, type=node.type)

    def visit_NumberIR(self, node):
        return self.constant(node)

    def visit_StringLiteralIR(self, node):
        return self.constant(node)

    def visit_BooleanIR(self, node):
        return self.constant(node)
