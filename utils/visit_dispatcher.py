from functools import cache


class VisitDispatcher:
    __visitor_name__ = "visit_"
    __allow_generic__ = False

    @cache
    def dispatch(self, node_type):
        method_name = self.__visitor_name__ + node_type.__name__

        method = getattr(self, method_name, None)

        if method is None and self.__allow_generic__:
            method = getattr(self, "generic_visit", None)

        if method is None:
            raise NotImplementedError(
                f"Method {method_name} not implemented " f"in {self.__class__.__name__}"
            )

        return method

    def visit(self, node):
        return self.dispatch(type(node))(node)
