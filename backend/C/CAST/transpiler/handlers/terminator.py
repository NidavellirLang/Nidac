from utils.traversal import v_args

from .c_utils import *
from ...nodes import *


class TerminatorMixin:
    @v_args(childs=True)
    def visit_Return(self, node, childs):
        return CReturn(value=childs.get("value"))

    @v_args(childs=True)
    def visit_Branch(self, node, childs):
        true_target = block_id_to_name(node.true.id)
        false_target = block_id_to_name(node.false.id)

        return CIf(
            condition=childs.condition,
            body=(CGoto(target=true_target),),
            elses=CElse(
                body=(CGoto(target=false_target),),
            ),
        )

    def visit_Jump(self, node):
        name = block_id_to_name(node.target.id)
        return CGoto(target=name)
