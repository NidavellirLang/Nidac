from utils.errors import *
from language.types import Type, FieldEnabledType
from HIR.irs import VariableIR, FieldAccessIR
from ...mirs import *


class StmtWalker:
    def visit_FunctionIR(self, node):
        assert isinstance(node.type, Type)

        args = [self.lower_expr(arg) for arg in node.args]
        body = self.lower_suite(node.body)

        return FunctionMIR(
            id=node.node_id,
            type=self.type_converter(node.type),
            args=args,
            body=body,
            is_main=node.is_main_func,
        )

    def visit_ClassIR(self, node):
        fields = [self.lower_expr(field) for field in node.fields]
        methods = self.lower_module(node.methods)
        magics = {
            mkind: self.lower_stmt(m)
            for mkind, m in node.magics.items()
            if m is not None
        }

        return ClassMIR(
            id=node.node_id,
            type=self.type_converter(node.type),
            fields=fields,
            methods=methods,
            magics=magics,
        )

    def visit_ReturnIR(self, node):
        return ReturnMIR(value=self.lower_expr(node.value))

    def visit_DeclareIR(self, node):
        return DeclareMIR(
            target=node.node_id,
            type=self.type_converter(node.type),
            value=self.lower_expr(node.value),
        )

    def visit_GlobalDeclareIR(self, node):
        return GlobalDeclareMIR(
            target=node.node_id,
            type=self.type_converter(node.type),
            value=self.lower_expr(node.value),
        )

    def visit_GlobalAssignIR(self, node):
        sym = self.get_symbol(node)
        lookup = sym.declared
        assert lookup is not None
        return GlobalAssignMIR(target=lookup.node_id, value=self.lower_expr(node.value))

    def visit_AssignIR(self, node):
        if isinstance(node.target, VariableIR):
            sym = self.get_symbol(node)
            lookup = sym.declared
            assert lookup is not None
            return AssignMIR(target=lookup.node_id, value=self.lower_expr(node.value))
        elif isinstance(node.target, FieldAccessIR):
            target = self.lower_expr(node.target)
            return FieldAssignMIR(target=target, value=self.lower_expr(node.value))

        assert 0, node.target.node_id

    def visit_DeclareOnlyIR(self, node):
        return DeclareOnlyMIR(target=node.node_id, type=self.type_converter(node.type))

    def visit_IntrinsicCallIR(self, node):
        return IntrinsicCallMIR(
            intrinsic=node.intrinsic,
            args=[self.lower_expr(arg) for arg in node.args],
        )

    def visit_StmtExprIR(self, node):
        expr = self.lower_expr(node.expr)
        return StmtExprMIR(expr=expr)

    def _lower_elif(self, elifs, elses):
        if not elifs:
            return self.lower_suite(elses.body) if elses is not None else []

        current = elifs[0]

        return [
            IfMIR(
                condition=self.lower_expr(current.cond),
                then=self.lower_suite(current.body),
                false=self._lower_elif(elifs[1:], elses),
            )
        ]

    def visit_IfIR(self, node):
        return IfMIR(
            condition=self.lower_expr(node.cond),
            then=self.lower_suite(node.body),
            false=self._lower_elif(node.elifs, node.elses),
        )

    def visit_BlockIR(self, node):
        # BlockIR (bare block / if-merges in HIR) is a transparent
        # grouping: there is no BlockMIR, so lower it to a flat stmt
        # list and let the enclosing suite extend with it.
        return self.lower_suite(node.body)
