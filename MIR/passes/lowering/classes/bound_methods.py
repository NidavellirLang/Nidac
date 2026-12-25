from utils.rewriter import Lift, Rewriter

from utils import VisitDispatcher

from language.types import *

from ....mirs import *
from ....mirs.base import StmtMIR


class BoundMethodsPass(VisitDispatcher, Rewriter):
    targets = (FieldAccessMIR, CallMIR)
    statement_types = (StmtMIR,)

    def id_alloc(self):
        return self.ctx["id_alloc"].alloc()

    def _is_bound(self, node):
        return isinstance(node, BoundBoxCreate) or isinstance(
            getattr(node, "type", None), BoundFunctionRefType
        )

    def _create_bound_box(self, target, method, type):
        return BoundBoxCreate(receiver=target, method=method, type=type)

    def _get_method(self, box_ident, type):
        return BoundBoxGetMethod(bound_box=box_ident, type=type)

    def _get_receiver(self, box_ident, type):
        return BoundBoxGetReceiver(bound_box=box_ident, type=type)

    def visit_FieldAccessMIR(self, node: FieldAccessMIR):
        if not isinstance(node.type, BoundFunctionRefType):
            return node

        target = node.target

        if isinstance(target, VariableMIR):
            return self._create_bound_box(target.target, node.access, node.type)

        temp_id = self.id_alloc()
        temp_type = node.type.self_type

        assert temp_type is not None
        temp = DeclareMIR(target=temp_id, type=temp_type, value=target)

        return Lift((temp,), self._create_bound_box(temp_id, node.access, temp_type))

    def visit_CallMIR(self, node: CallMIR):
        callee = node.callee

        if not self._is_bound(callee):
            return node

        if isinstance(callee, VariableMIR):
            return CallMIR(
                callee=self._get_method(callee.target, callee.type),
                args=[
                    self._get_receiver(callee.target, callee.type.self_type),
                    *node.args,
                ],
            )

        box_id = self.id_alloc()
        temp = DeclareMIR(target=box_id, type=callee.type, value=callee)

        return Lift(
            (temp,),
            CallMIR(
                callee=self._get_method(box_id, callee.type),
                args=[self._get_receiver(box_id, callee.type.self_type), *node.args],
            ),
        )
