from ...mirs import *
from utils.errors import *
from language.types import BoundFunctionRefType, Type, FieldEnabledType


class ExprWalker:
    def visit_ParameterIR(self, node):
        assert node.type is not None

        return ParamMIR(id=node.node_id, type=self.type_converter(node.type))

    def visit_BinaryOpIR(self, node):
        assert node.type is not None

        return BinaryOpMIR(
            left=self.lower_expr(node.left),
            op=node.op,
            right=self.lower_expr(node.right),
        )

    def visit_VariableIR(self, node):
        assert node.type is not None

        sym = self.get_symbol(node)
        lookup = sym.lookup
        assert lookup is not None

        return VariableMIR(
            target=lookup.node_id,
            type=self.type_converter(node.type),
        )

    def visit_CallIR(self, node):
        assert node.type is not None

        return CallMIR(
            callee=self.lower_expr(node.target),
            args=[self.lower_expr(arg) for arg in node.args],
        )

    def _get_accessible_fields(self, type: FieldEnabledType):
        sym = self.symbol_table.lookup_symbol_id(type.ref.dataslot_id)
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
        assert isinstance(target.type, FieldEnabledType), target.type

        fields = self._get_accessible_fields(target.type)
        assert node.access in fields

        return FieldAccessMIR(
            target=target,
            access=self._get_id_from_sym(fields[node.access]),
            type=self.type_converter(node.type),
        )

    # constants

    def constant(self, node):
        assert node.type is not None

        return ConstantMIR(value=node.value, type=self.type_converter(node.type))

    def visit_NumberIR(self, node):
        return self.constant(node)

    def visit_StringLiteralIR(self, node):
        return self.constant(node)

    def visit_BooleanIR(self, node):
        return self.constant(node)
