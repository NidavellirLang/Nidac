from ...nodes import CNumber


class ValueMixin:
    def visit_Constant(self, node):
        return CNumber(value=node.value, type=node.type)
