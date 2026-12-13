from utils.traversal import v_args

from .c_utils import *
from ...nodes import *


class TerminatorMixin:
    @v_args(childs=True)
    def visit_ReturnLIR(self, node, childs):
        assert "value" in childs, "ReturnLIR without value"
        return CReturn(value=childs.value)

    @v_args(childs=True)
    def visit_BranchLIR(self, node, childs):
        true_target = block_id_to_name(node.true.id)
        false_target = block_id_to_name(node.false.id)

        return CIf(
            condition=childs.condition,
            body=(CGoto(target=true_target),),
            elses=CElse(
                body=(CGoto(target=false_target),),
            ),
        )

    def visit_JumpLIR(self, node):
        name = block_id_to_name(node.target.id)
        return CGoto(target=name)
