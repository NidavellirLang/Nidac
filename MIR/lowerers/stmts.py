from ..mirs import *
from utils.errors import *


class StmtWalker:
    def get_name(self, node):
        if hasattr(node, "name"):
            return self.get_name(node.name)
        elif hasattr(node, "target"):
            return self.get_name(node.target)
        elif isinstance(node, str):
            return node

        return None

    def _define_function(self, node):
        fn_id = self.function_ids.get(id(node))

        if fn_id is None:
            fn_id = self.id_alloc.alloc()
            self.function_ids[id(node)] = fn_id

        fn_name = self.get_name(node)
        assert fn_name is not None

        return self.allocs.define_function(fn_name, fn_id, node.type)

    def _register_function(self, func, is_main=False):
        if is_main:
            if self.module.initializer is not None:
                raise NidavellirError("Main function already defined")

            self.module.initializer = func

        else:
            self.module.functions.append(func)

    def visit_FunctionIR(self, node):
        args = [
            self.allocs.param(self.get_name(arg), arg.type, index)
            for index, arg in enumerate(node.args)
        ]

        fn_id = self._define_function(node)

        func = Function(
            args=args,
            body=self.lower_suite(node.body),
            type=node.type,
            id=fn_id,
        )

        self._register_function(func, is_main=node.is_main_func)

    def visit_DeclareIR(self, node):
        value = self.lower_expr(node.value)
        self.emit(self.allocs.declare(node.target.name, node.type, value))

    def visit_ReturnIR(self, node):
        value = self.lower_expr(node.value)
        self.emit(Return(value=value))

    def visit_StmtExprIR(self, node):
        self.lower_expr(node.expr)
