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
    IGNORED = ()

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

    def on_dispatch_end(self, node, kind="node", optional=False):
        """Hook run after all handlers for ``node`` have run; no-op by default."""

    def dispatch(self, node, kind="node", optional=False):
        """Invoke the handler for ``node``'s type, recursing via handler code."""

        handler = self._resolve(type(node))

        if handler is None:
            if optional or type(node) in self.IGNORED:
                # Same as MultiWalker: a scoped node without a handler
                # still brackets its children's descent with a scope.
                if getattr(type(node), "__scope__", False):
                    self.enter_scope(node)

                    try:
                        self.on_dispatch_end(node, kind, optional)
                    finally:
                        self.exit_scope(node)
                else:
                    self.on_dispatch_end(node, kind, optional)

                return

            raise NidavellirInternalError(f"Unsupported {kind}: {type(node).__name__}")

        if getattr(type(node), "__scope__", False):
            self.enter_scope(node)

            try:
                res = handler(node)
                self.on_dispatch_end(node, kind, optional)
                return res
            finally:
                self.exit_scope(node)

        res = handler(node)
        self.on_dispatch_end(node, kind, optional)
        return res


class MultiWalker(Walker):
    """Walker that runs every matching handler sequentially.

    ``Walker.dispatch`` stops at the first matching handler; this
    variant resolves all handlers across ``_targets()`` (in target
    order) and calls each of them, returning the last handler's
    result. It is meant for side-effecting visitor sets (analyzers,
    checks) run over a tree, where several visitors may care about
    the same node type. Handler tuples are cached per node type, so
    repeat dispatches pay only for the calls themselves. Visitors
    should be separate targets; merging them into one instance via
    multiple inheritance collapses to the first MRO match.
    """

    def __init__(self):
        super().__init__()
        self._handler_lists = {}

    def _resolve_all(self, node_type):
        handlers = self._handler_lists.get(node_type, _MISSING)

        if handlers is not _MISSING:
            return handlers

        name = f"{self.handler_prefix}{node_type.__name__}"
        collected = []

        for target in self._targets():
            handler = getattr(target, name, None)

            if handler is not None:
                collected.append(handler)

        handlers = tuple(collected)
        self._handler_lists[node_type] = handlers

        return handlers

    def on_dispatch_end(self, node, kind="node", optional=False):
        """Hook run after all handlers for ``node`` have run; no-op by default."""

    def dispatch(self, node, kind="node", optional=False):
        """Invoke every matching handler in target order."""

        handlers = self._resolve_all(type(node))

        if not handlers:
            if optional:
                # A scoped node with no handler (e.g. ClassAST in a walk
                # whose processors only care about functions) must still
                # open its scope around the descent into its children;
                # skipping the bracket silently flattens its subtree
                # into the enclosing scope.
                if getattr(type(node), "__scope__", False):
                    self.enter_scope(node)

                    try:
                        self.on_dispatch_end(node, kind=kind, optional=optional)
                    finally:
                        self.exit_scope(node)
                else:
                    self.on_dispatch_end(node, kind=kind, optional=optional)

                return

            raise NidavellirInternalError(f"Unsupported {kind}: {type(node).__name__}")

        if getattr(type(node), "__scope__", False):
            self.enter_scope(node)

            try:
                for handler in handlers:
                    handler(node)

                self.on_dispatch_end(node, kind=kind, optional=optional)

            finally:
                self.exit_scope(node)

            return

        for handler in handlers:
            handler(node)

        self.on_dispatch_end(node, kind=kind, optional=optional)
