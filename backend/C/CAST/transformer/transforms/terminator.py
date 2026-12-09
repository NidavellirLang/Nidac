from utils.traversal import v_args

from ...nodes import CReturn


class TerminatorMixin:
    @v_args(childs=True)
    def visit_Return(self, node, childs):
        return CReturn(value=childs.get("value"))
