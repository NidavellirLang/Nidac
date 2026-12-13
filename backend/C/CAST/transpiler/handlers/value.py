from ...nodes import CBool, CFloat, CNone, CNumber, CString


class ValueMixin:
    def visit_ConstantLIR(self, node):
        value = node.value

        if value is None:
            return CNone(type=node.type)

        if isinstance(value, bool):
            return CBool(value=value, type=node.type)

        if isinstance(value, int):
            return CNumber(value=value, type=node.type)

        if isinstance(value, float):
            return CFloat(value=value, type=node.type)

        if isinstance(value, str):
            return CString(value=value, type=node.type)

        raise NotImplementedError(type(value))
