from utils.rewriter import Rewriter, ReplaceMany

from utils import VisitDispatcher

from language.types import *

from ....mirs import *


class BoundMethodsPass(VisitDispatcher, Rewriter):
    targets = (FieldAccessMIR,)

    def id_alloc(self):
        return self.ctx["id_alloc"].alloc

    def _create_bound_box(self, target, method):
        return BoundBoxCreate(receiver=target, method=method)

    def visit_FieldAccessMIR(self, node: FieldAccessMIR):
        typ = node.type
        if isinstance(typ, BoundFunctionRefType):
            return self._create_bound_box(node.target, node.access)

        return node
