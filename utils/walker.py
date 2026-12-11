"""Recursive-descent walker shared by the lowering stages (HIR, MIR, LIR).

Unlike :class:`~utils.traversal.Traversal`, which walks a tree itself and
dispatches bottom-up to many processors, a ``Walker`` is driven by the stage
code: handlers explicitly recurse into children through the dispatch method
and collect results themselves. This is the shape of a lowering pass, where
statement order and scope lifetimes are the walker's own business.

Dispatch resolves ``<handler_prefix><NodeType>`` on the walker's handler
targets (itself by default; stages with handler mixins override
:meth:`_targets`) and memoizes the bound handler per node type, since bound
handlers are tied to the target instances of this walker.
"""

from .errors import NidavellirInternalError

_MISSING = object()


class Walker:
    #: Method-name prefix handlers are looked up by, e.g. ``visit_``.
    handler_prefix = "visit_"

    def __init__(self):
        self._handler_cache = {}

    def _targets(self):
        """Objects searched, in order, for handlers of a node type."""

        return (self,)

    def _resolve(self, node_type):
        handler = self._handler_cache.get(node_type, _MISSING)

        if handler is not _MISSING:
            return handler

        name = f"{self.handler_prefix}{node_type.__name__}"
        handler = None

        for target in self._targets():
            handler = getattr(target, name, None)

            if handler is not None:
                break

        self._handler_cache[node_type] = handler

        return handler

    def enter_scope(self, node):
        """Hook run before a scoped node's handler; no-op by default."""

    def exit_scope(self, node):
        """Hook run after a scoped node's handler; no-op by default."""

    def dispatch(self, node, kind="node"):
        """Invoke the handler for ``node``'s type, recursing via handler code."""

        handler = self._resolve(type(node))

        if handler is None:
            raise NidavellirInternalError(
                f"Unsupported {kind}: {type(node).__name__}"
            )

        if getattr(type(node), "__scope__", False):
            self.enter_scope(node)

            try:
                return handler(node)
            finally:
                self.exit_scope(node)

        return handler(node)
