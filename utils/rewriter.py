"""Layer-agnostic tree rewriting.

The rewriting counterpart of :mod:`utils.traversal`. A rewriter walks a node
tree in place and lets a pass replace or drop nodes; it knows nothing about a
specific layer, only the duck-typed node conventions:

* ``__children__`` - tuple of child field names (``str``)
  or child descriptors exposing ``name`` / ``optional``.
* A node counts as a plain value when its field is not a declared child, so
  scalars, types and identifiers are never rewritten.

Passes subclass :class:`Rewriter` and implement :meth:`Rewriter.visit`. They
are run by :func:`run_passes`, which chains several passes over one root.

Directives returned from ``visit``:

* a node of the same type - replaces the node (same instance = no change);
* ``Remove`` - drops the node from a list and clears optional parents;
* ``ReplaceMany(nodes)`` - expands into several nodes;
* ``Lift(statements, expr)`` - replaces the node with ``expr`` and emits
  ``statements`` immediately before the enclosing statement (see
  ``Rewriter.statement_types``);
* ``None`` in the singular position of a required child is an error.

A pass must not reassign ``node.type`` on a node that already exists
(NEP-0004): a node's type is fixed when the node is created. To change a
type, return a new node built with the new type instead.
"""

from dataclasses import dataclass, is_dataclass
from functools import lru_cache

__all__ = [
    "Lift",
    "Remove",
    "ReplaceMany",
    "RewriteContractError",
    "Rewriter",
    "child_specs",
    "is_node",
    "run_passes",
]


_MISSING = object()


class RewriteContractError(TypeError):
    """A pass broke the rewriting contract."""


class _Directive:
    __slots__ = ()


class Remove(_Directive):
    """Drop the visited node from its parent list."""

    __slots__ = ()
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance


@dataclass(frozen=True, slots=True)
class ReplaceMany(_Directive):
    """Replace a node with several nodes.

    Only valid in a list slot; the entries are re-visited when the pass asks
    for ``revisit = "node"``.
    """

    nodes: tuple


@dataclass(frozen=True, slots=True)
class Lift(_Directive):
    """Replace a node with ``expr``, emitting ``statements`` immediately
    before the enclosing statement.

    This is how a visit that needs a temporary (``temp = <expr>``) works
    from an expression position, where splice-in statements are illegal:
    the statements are collected while walking and flushed into the
    nearest enclosing statement list (see ``Rewriter.statement_types``),
    directly ahead of the statement that contains the lifted node. A
    ``Lift`` that never reaches a statement list is a contract error.

    Lifted statements are hoisted over everything between them and the
    enclosing statement, so they must be safe to evaluate there (plain
    temporary assignments of already-required subexpressions are the
    intended use).
    """

    statements: tuple
    expr: object


@lru_cache
def child_specs(cls):
    """Normalise ``__children__`` into ``Child`` entries.

    Raises :class:`RewriteContractError` when a declared child is not a
    dataclass field, since rewriting it would silently do nothing.
    """

    declared = getattr(cls, "__children__", ())

    specs = []

    for entry in declared:
        if isinstance(entry, str):
            specs.append(_Spec(entry, False))
        elif isinstance(entry, (tuple, list)):
            raise RewriteContractError(
                f"{cls.__name__} child {entry!r} is unsupported; "
                "use a name or a Child(name, optional=...)"
            )
        else:
            specs.append(_Spec(entry.name, getattr(entry, "optional", False)))

    known = getattr(cls, "__dataclass_fields__", {})

    if known:
        unknown = [spec.name for spec in specs if spec.name not in known]

        if unknown:
            raise RewriteContractError(
                f"{cls.__name__} declares unknown children: {', '.join(unknown)}"
            )

    return tuple(specs)


@dataclass(frozen=True, slots=True)
class _Spec:
    name: str
    optional: bool


def is_node(value):
    """Any object that declares children is a rewrite node.

    Matches the traversal's notion of a node: an object with ``__children__``, or a non-type dataclass instance.
    """

    return hasattr(value, "__children__") or (
        is_dataclass(value) and not isinstance(value, type)
    )


class Rewriter:
    """In-place rewriter over a node tree.

    Configure per pass with class attributes:

    ``order``    - ``"pre"`` (visit before children) or ``"post"`` (after).
    ``revisit``  - ``"never"`` (default) or ``"node"`` to re-visit a node the
                   pass replaced until it settles.
    ``max_revisits`` - safety budget for ``revisit = "node"``.
    ``targets``  - node types the ``visit`` handler accepts.
    ``statement_types`` - node types considered statements; ``Lift``
    statements flush into the nearest list of these, immediately before
    the statement that contains the lifted node. Empty (default) means
    ``Lift`` is unsupported and will error.

    A pass may define ``on_finished(root)``: called once after a
    successful walk with the rewritten root. Its return value replaces
    the root when not ``None``; returning ``None`` keeps the root (for
    cleanup-only hooks).
    """

    order = "post"
    revisit = "never"
    max_revisits = 8
    targets = ()
    statement_types = ()

    def matches(self, node):
        return not self.targets or isinstance(node, self.targets)

    def run(self, node, ctx=None):
        self.ctx = ctx

        if self.order not in ("pre", "post"):
            raise RewriteContractError(
                f"{type(self).__name__} has invalid order {self.order!r}"
            )

        self.changed = False
        self._pending = []

        self._call_intr("__post_init__")

        # A list root (e.g. a converter's top-level node list before a
        # module-assembly pass wraps it) rewrites element-wise, exactly
        # like a list field: replacements, Remove and ReplaceMany all
        # apply per element. Without this the pass sees only the list
        # itself, matches nothing, and silently does nothing.
        if isinstance(node, list):
            result = self._rewrite_list(node)
        else:
            result = self._walk(node, self.max_revisits)

            if isinstance(result, Lift):
                raise RewriteContractError(
                    f"{type(self).__name__} produced Lift at the root; "
                    "lifted statements need an enclosing statement list"
                )

        self._check_pending()

        return self._call_intr("on_finished", result)

    def _call_intr(self, name, result=None):
        finisher = getattr(self, name, None)

        if callable(finisher):
            finished = finisher(result)

            if finished is not None:
                result = finished

        return result

    def _check_pending(self):
        if self._pending:
            raise RewriteContractError(
                f"{type(self).__name__} lifted "
                f"{len(self._pending)} statement(s) that never reached a "
                "statement list (see statement_types)"
            )

    def _rewrite_list(self, items):
        rewritten = []

        for item in items:
            if not is_node(item):
                rewritten.append(item)
                continue

            start = len(rewritten)
            self._flatten(self._walk(item, self.max_revisits), rewritten)

            if not self._pending:
                continue

            if self.statement_types and isinstance(item, self.statement_types):
                # Statements lifted from this item go immediately before
                # it -- and drop away with it if it was removed.
                rewritten[start:start] = self._pending
                self._pending = []

        return rewritten

    def _unwrap_lift(self, result):
        """``(statements, expr)`` for a Lift result, else ``((), result)``."""

        if not isinstance(result, Lift):
            return (), result

        if not result.statements:
            raise RewriteContractError(f"{type(self).__name__} produced an empty Lift")

        for statement in result.statements:
            if not is_node(statement):
                raise RewriteContractError(
                    f"{type(self).__name__}.Lift contains "
                    f"{type(statement).__name__}"
                )

        if len({id(s) for s in result.statements}) != len(result.statements):
            raise RewriteContractError(
                f"{type(self).__name__}.Lift reuses the same instance"
            )

        if isinstance(result.expr, _Directive) or not is_node(result.expr):
            raise RewriteContractError(
                f"{type(self).__name__}.Lift.expr is "
                f"{type(result.expr).__name__}, expected a node"
            )

        self.changed = True
        return result.statements, result.expr

    def visit(self, node):
        return node

    # ------------------------------------------------------------------
    # Walk
    # ------------------------------------------------------------------

    def _walk(self, node, budget):
        if self.order == "pre":
            original = node
            node = self._settle(node, budget)

            if not is_node(node):
                return node

            # A replaced instance already carries its own children, and its
            # shape may differ from the original; leave it to the parent.
            if not isinstance(node, type(original)):
                return node

        # Replacing a node in place would keep its stale children; only recurse
        # into it when the original instance survives.
        for spec in child_specs(type(node)):
            self._rewrite_field(node, spec)

        if self.order == "post":
            node = self._settle(node, budget)

        return node

    def _visit_checked(self, node):
        # NEP-0004: `type` is assigned once, when the node is created.
        # Snapshot it around `visit`; if the pass reassigns it on this
        # (already existing) node, that is a contract error regardless of
        # what the pass returns -- return a new node with the new type.
        before = getattr(node, "type", _MISSING)
        result = self.visit(node)

        if before is not _MISSING and getattr(node, "type", _MISSING) is not before:
            raise RewriteContractError(
                f"{type(self).__name__} changed {type(node).__name__}.type; "
                "a node's type is fixed at creation -- "
                "return a new node with the new type instead"
            )

        return result

    def _settle(self, node, budget):
        if not self.matches(node):
            return node

        original = node
        result = self._visit_checked(node)

        while True:
            if result is None or isinstance(result, _Directive):
                return result

            if not is_node(result):
                raise RewriteContractError(
                    f"{type(self).__name__}.visit returned {type(result).__name__}"
                )

            if result is original:
                return result

            self.changed = True

            if self.revisit != "node":
                return result

            if budget <= 0:
                raise RewriteContractError(
                    f"{type(self).__name__} did not converge on "
                    f"{type(original).__name__}"
                )

            original = result

            if not self.matches(result):
                return result

            result = self._visit_checked(result)
            budget -= 1

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _flatten(self, result, out):
        statements, result = self._unwrap_lift(result)
        self._pending.extend(statements)

        if isinstance(result, Remove):
            self.changed = True
            return

        if result is None:
            raise RewriteContractError(
                f"{type(self).__name__} returned None in a list slot; use Remove"
            )

        if isinstance(result, ReplaceMany):
            self._validate_many(result)
            self.changed = True

            for item in result.nodes:
                if self.revisit == "node":
                    item = self._settle(item, self.max_revisits)

                self._flatten(item, out)

            return

        if not is_node(result):
            raise RewriteContractError(
                f"{type(self).__name__} produced {type(result).__name__}"
            )

        out.append(result)

    def _validate_many(self, directive):
        nodes = directive.nodes

        if not nodes:
            raise RewriteContractError(
                f"{type(self).__name__} produced an empty ReplaceMany"
            )

        for item in nodes:
            if not is_node(item):
                raise RewriteContractError(
                    f"{type(self).__name__}.ReplaceMany contains "
                    f"{type(item).__name__}"
                )

        if len({id(item) for item in nodes}) != len(nodes):
            raise RewriteContractError(
                f"{type(self).__name__}.ReplaceMany reuses the same instance"
            )

    def _rewrite_field(self, node, spec):
        value = getattr(node, spec.name)

        if isinstance(value, list):
            setattr(node, spec.name, self._rewrite_list(value))
            return

        if isinstance(value, dict):
            rewritten = {}

            for key, item in value.items():
                if not is_node(item):
                    rewritten[key] = item
                    continue

                result = self._walk(item, self.max_revisits)
                statements, result = self._unwrap_lift(result)
                self._pending.extend(statements)

                if result is None or isinstance(result, _Directive):
                    raise RewriteContractError(
                        f"{type(self).__name__} produced {type(result).__name__} "
                        f"in dict {type(node).__name__}.{spec.name}[{key!r}]"
                    )

                rewritten[key] = result

            setattr(node, spec.name, rewritten)
            return

        if value is None:
            if not spec.optional:
                raise RewriteContractError(
                    f"{type(node).__name__}.{spec.name} is required but is None"
                )
            return

        if not is_node(value):
            raise RewriteContractError(
                f"{type(node).__name__}.{spec.name} is not a node"
            )

        result = self._walk(value, self.max_revisits)
        statements, result = self._unwrap_lift(result)
        self._pending.extend(statements)

        if result is None:
            if not spec.optional:
                raise RewriteContractError(
                    f"{type(self).__name__} removed required "
                    f"{type(node).__name__}.{spec.name}"
                )

            self.changed = True
            setattr(node, spec.name, None)
            return

        if isinstance(result, _Directive):
            raise RewriteContractError(
                f"{type(self).__name__} produced {type(result).__name__} "
                f"in singular {type(node).__name__}.{spec.name}"
            )

        setattr(node, spec.name, result)


def run_passes(root, passes, ctx=None):
    """Run ``passes`` (Rewriter subclasses or instances) over ``root``.

    Each pass rewrites the tree in place; the pass's result replaces the root,
    so a pre-order pass may swap the root itself.
    """
    if isinstance(passes, (list, tuple)):
        for pass_ in passes:
            rewriter = pass_() if isinstance(pass_, type) else pass_
            root = rewriter.run(root, ctx)

            if root is None:
                raise RewriteContractError(
                    f"{type(rewriter).__name__} removed the root node"
                )
    else:
        rewriter = passes() if isinstance(passes, type) else passes
        root = rewriter.run(root, ctx)

        if root is None:
            raise RewriteContractError(
                f"{type(rewriter).__name__} removed the root node"
            )

    return root
