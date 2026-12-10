"""Layer-agnostic tree traversal for compiler processors.

The traversal is shared by every compiler layer (AST, Symbol, HIR, LIR, ...)
and therefore knows nothing about any of them. It only relies on duck-typed
node conventions:

* ``__children__`` - optional tuple of child field names (``str``) or child
  descriptors exposing ``name`` / ``optional``. Nodes without the attribute
  are treated as leaves.
* ``__scope__`` - optional bool marking the node as a scope boundary.

Entry points, counters, AST flags and handlers in the child tuple only work if
their default is ``None``: a scalar is never descended into, so anything that
lives inside a node has to be referenced as a child. List fields may mix nodes
with plain values; the non-node entries are ignored.

Processors are plain classes registered per layer. They expose
``visit_<NodeType>`` methods, may restrict themselves to a node subset with a
``targets`` attribute, and opt into extra arguments through :func:`v_args`.
Results travel up as namespaced child results; processors without a namespace
are keyed by their own class. :meth:`Traversal.run` returns the per-root
result maps, and :meth:`Traversal.evaluate` does the same for a single root.
Processors can also derive side
data of their own and publish it upward: each node hands its children a mutable
:class:`DerivedData` bucket, and whatever a child writes there is merged into
the bucket of its parent. Buckets are per node and per namespace, so nested
scopes and separate processors never mix.
"""

from collections.abc import Mapping
from dataclasses import dataclass, is_dataclass

from .errors import NidavellirInternalError

__all__ = [
    "Child",
    "ChildResults",
    "DerivedData",
    "Parent",
    "Traversal",
    "iter_children",
    "v_args",
    "vc_args",
]


_MISSING = object()


@dataclass(frozen=True, slots=True)
class Child:
    """Marks a ``__children__`` entry as optional.

    Plain field names are required children; wrapping one in ``Child`` allows
    it to be ``None`` (or absent) without aborting the traversal.
    """

    name: str
    optional: bool = False


def v_args(parent=False, is_child=False, childs=False, derived_data=False):
    """Declare the optional arguments handed to a visit method.

    ``derived_data`` hands the handler the mutable bucket its children wrote to,
    so it can both read what they derived and add its own. Handlers that only
    consume it get a detached copy, leaving the bucket for their parent.
    """

    def decorator(func):
        func.__parent__ = parent
        func.__is_child__ = is_child
        func.__req_children__ = childs
        func.__derived_data__ = derived_data
        return func

    return decorator


def vc_args(ctx=False):
    """Declare that a processor wants the compilation context injected."""

    def decorator(classes):
        classes.__req_ctx__ = ctx
        return classes

    return decorator


@dataclass(slots=True)
class Parent:
    this: object
    parent: "Parent | None"


class _DictResults(dict):
    """Marks child results that came from a dict-valued field, so they are
    not confused with a single child's plain result mapping."""


class ChildResults(Mapping):
    __slots__ = ("_data",)

    def __init__(self, data=None):
        self._data = {} if data is None else data

    def __getitem__(self, key):
        return self._data[key]

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)

    def __getattr__(self, name):
        try:
            return self._data[name]
        except KeyError:
            raise AttributeError(f"Child result '{name}' does not exist") from None

    def __repr__(self):
        return f"ChildResults({self._data!r})"


class DerivedData(Mapping):
    """Mutable bucket processors record derived side data into.

    Each scope in the tree owns one bucket, shared by every node below it until
    the next scope starts its own. Inside a bucket every namespace (processor)
    gets its own key/value store, so processors never read each other's data
    and nested scopes never mix.

    Handlers decorated with ``@v_args(derived_data=True)`` receive the live view
    of their own namespace: they read what their children recorded by attribute
    access (``derived.returned``) and append their own findings with
    :meth:`accumulate`, which their parent then sees.
    """

    __slots__ = ("_namespaces", "_namespace")

    def __init__(self, namespaces=None, namespace=None):
        self._namespaces = {} if namespaces is None else namespaces
        self._namespace = namespace

    def for_namespace(self, namespace):
        """A live view of ``namespace``'s store inside this bucket."""

        self._namespaces.setdefault(namespace, {})

        return DerivedData(self._namespaces, namespace)

    def accumulate(self, name, *values):
        """Append values under ``name``, creating the list on first write."""

        self._store().setdefault(name, []).extend(values)

    def _store(self):
        return self._namespaces.setdefault(self._namespace, {})

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)

        return self._store().setdefault(name, [])

    def __getitem__(self, namespace):
        return self._namespaces[namespace]

    def __iter__(self):
        return iter(self._namespaces)

    def __len__(self):
        return len(self._namespaces)

    def __repr__(self):
        return f"DerivedData({self._namespaces!r})"


def _child_spec(spec):
    if isinstance(spec, str):
        return spec, False

    return spec.name, spec.optional


def is_node(value):
    """Whether a child field value should be traversed as a node.

    Layer agnostic: any object declaring ``__children__`` or built as a
    dataclass counts as a node, everything else is a plain value.
    """

    return hasattr(value, "__children__") or is_dataclass(type(value))


def iter_children(node):
    """Yield ``(field_name, child_or_child_list)`` for a node's children.

    Missing fields are skipped, ``None`` is skipped when the field is declared
    optional and rejected otherwise. Nodes without ``__children__`` simply
    yield nothing.
    """

    for spec in getattr(type(node), "__children__", ()):
        name, optional = _child_spec(spec)

        value = getattr(node, name, _MISSING)

        if value is _MISSING:
            continue

        if value is None:
            if optional:
                continue
            raise ValueError(f"{type(node).__name__}.{name} cannot be None")

        if isinstance(value, list):
            yield name, [item for item in value if is_node(item)]
            continue

        if isinstance(value, dict):
            yield name, {
                key: item for key, item in value.items() if is_node(item)
            }
            continue

        if is_node(value):
            yield name, value
            continue

        raise TypeError(
            f"Invalid child field: {type(node).__name__}.{name}, {getattr(node, name)}"
        )


class Traversal:
    """Walks a node tree and dispatches to the registered processors.

    Result collection is key based: processors declaring a shared
    ``namespace`` contribute under that key, which lets a processor consume
    child results produced by another one. At most one
    processor instance may define ``on_finished()``; when present, :meth:`run`
    returns whatever it returns and no result maps are retained. Subclasses
    prepare roots per run by overriding :meth:`before_run` instead of
    :meth:`run`.
    """

    PROCESSORS = ()

    #: Layers whose nodes reference each other (back references, cycles) set
    #: this so every node is handed to the processors once.
    VISIT_ONCE = False

    __slots__ = (
        "ctx",
        "processors",
        "lifecycle_processors",
        "bucket",
        "seen",
        "finisher",
        "collect_keys",
    )

    def __init__(self, ctx=None, processors=None):
        self.ctx = ctx
        self.processors = []
        #: ``__no_visitor__`` processors: only ``on_*`` hooks, never dispatched.
        self.lifecycle_processors = []
        self.bucket = DerivedData({})
        self.seen = set() if self.VISIT_ONCE else None
        #: The single processor defining ``on_finished``, if any.
        self.finisher = None
        #: Result keys worth collecting: processors requesting child results.
        self.collect_keys = frozenset()

        self.init_processors(
            self.PROCESSORS if processors is None else processors,
        )

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------

    def init_processors(self, processors):
        for processor in processors:
            if isinstance(processor, type):
                if getattr(processor, "__req_ctx__", False):
                    processor = processor(ctx=self.ctx)
                else:
                    processor = processor()

            if getattr(processor, "__no_visitor__", False):
                self.lifecycle_processors.append(processor)
            else:
                self.processors.append(processor)

        finishers = [
            processor
            for processor in (*self.processors, *self.lifecycle_processors)
            if callable(getattr(processor, "on_finished", None))
        ]

        if len(finishers) > 1:
            names = ", ".join(type(p).__name__ for p in finishers)
            raise NidavellirInternalError(
                f"Only one processor may define on_finished, got: {names}"
            )

        self.finisher = finishers[0] if finishers else None

        def requests_childs(processor):
            for name in dir(processor):
                fn = getattr(processor, name, None)
                fn = getattr(fn, "__func__", fn)

                if callable(fn) and getattr(fn, "__req_children__", False):
                    return True

            return False

        self.collect_keys = frozenset(
            self.result_key(processor)
            for processor in self.processors
            if requests_childs(processor)
        )

    def result_key(self, processor):
        """Key under which ``processor``'s results are collected.

        A processor may declare a shared ``namespace`` class attribute so
        several processors contribute under one key; everyone else is
        keyed by their own class, so requesting child results needs no
        namespace setup.
        """
        return getattr(processor, "namespace", None) or type(processor)

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def visit_name(self, node):
        return f"visit_{type(node).__name__}"

    def is_req(self, processor, node):
        targets = getattr(processor, "targets", None)

        if targets is None:
            return True

        return isinstance(node, targets)

    def is_scope(self, node):
        return getattr(node, "__scope__", False)

    def requires_child_response(self, fn):
        return getattr(fn, "__req_children__", False)

    def get_matching_processors(self, node):
        name = self.visit_name(node)
        matching = []

        for processor in self.processors:
            if not self.is_req(processor, node):
                continue

            specific = getattr(processor, name, None)
            generic = getattr(processor, "visit", None)

            if specific is None and generic is None:
                if getattr(processor, "__require_visitor__", True):
                    raise NidavellirInternalError(
                        f"Visitor {type(processor).__name__} does not handle "
                        f"node type {type(node).__name__} "
                        f"(looking for visit method '{name}')"
                    )

                continue

            matching.append((processor, specific, generic))

        return matching

    def requires_derived(self, fn):
        return getattr(fn, "__derived_data__", False)

    def derived_for(self, fn, namespace):
        """The namespace-scoped bucket handed to ``fn``."""

        if not self.requires_derived(fn):
            return None

        return self.bucket.for_namespace(namespace)

    def func_caller(self, fn, parent, is_child, children_response, derived_data, *args):
        func = getattr(fn, "__func__", fn)
        kw = {}

        if getattr(func, "__parent__", False):
            kw["parent"] = parent

        if getattr(func, "__is_child__", False):
            kw["is_child"] = is_child

        if getattr(func, "__req_children__", False):
            kw["childs"] = children_response

        if getattr(func, "__derived_data__", False):
            kw["derived"] = derived_data

        return fn(*args, **kw)

    # ------------------------------------------------------------------
    # Child result handling
    # ------------------------------------------------------------------

    def process_children(self, node, parent, required_namespaces):
        child_results = {}

        for name, child in iter_children(node):
            if isinstance(child, list):
                result = [
                    self.visit(item, parent, True, required_namespaces)
                    for item in child
                    if item is not None
                ]
            elif isinstance(child, dict):
                result = _DictResults(
                    {
                        key: self.visit(item, parent, True, required_namespaces)
                        for key, item in child.items()
                        if item is not None
                    }
                )
            else:
                result = self.visit(child, parent, True, required_namespaces)

            child_results[name] = result

        return child_results

    def calculate_children(self, namespace, children_response, node=None, visitor_name=None):
        final = {}

        node_info = ""
        if node is not None:
            node_type = type(node).__name__
            node_id = getattr(node, "node_id", None)
            node_id_info = f"(node_id={node_id})" if node_id is not None else ""
            node_info = f" while visiting node {node_type} {node_id_info}".strip()

        visitor_info = ""
        if visitor_name is not None:
            visitor_info = f" by visitor {visitor_name}"

        for child_name, child_response in children_response.items():
            if isinstance(child_response, _DictResults):
                response = {}

                for key, item in child_response.items():
                    value = item.get(namespace)

                    if value is None:
                        raise NidavellirInternalError(
                            f"Visitor {namespace!r}{visitor_info} did not produce a result "
                            f"for child '{child_name}'{node_info}"
                        )

                    response[key] = value

                final[child_name] = response
                continue

            if isinstance(child_response, list):
                response = []

                for item in child_response:
                    value = item.get(namespace)

                    if value is None:
                        raise NidavellirInternalError(
                            f"Visitor {namespace!r}{visitor_info} did not produce a result "
                            f"for child '{child_name}'{node_info}"
                        )

                    response.append(value)

                final[child_name] = response
                continue

            value = child_response.get(namespace)

            if value is None:
                raise NidavellirInternalError(
                    f"Visitor {namespace!r}{visitor_info} did not produce a result "
                    f"for child '{child_name}'{node_info}"
                )

            final[child_name] = value

        return ChildResults(final)

    # ------------------------------------------------------------------
    # Core walk
    # ------------------------------------------------------------------

    def visit(self, node, parent=None, is_child=False, required_namespaces=None):
        if self.seen is not None:
            node_id = id(node)

            if node_id in self.seen:
                return {}

            self.seen.add(node_id)

        current = Parent(node, parent)

        scoped = self.is_scope(node)
        enclosing = self.bucket

        if scoped:
            self.on_enter_scope(node)

            # A scope opens its own bucket; everything until the matching exit
            # writes there, so nested scopes never mix.
            self.bucket = DerivedData({})

        try:
            matching = self.get_matching_processors(node)

            requested = set()
            interested = set()

            for processor, specific, generic in matching:
                interested.add(self.result_key(processor))

                requires_response = (
                    self.requires_child_response(specific)
                    if specific is not None
                    else False
                ) or (
                    self.requires_child_response(generic)
                    if generic is not None
                    else False
                )

                if not requires_response:
                    continue

                requested.add(self.result_key(processor))

            if required_namespaces is not None:
                requested.intersection_update(required_namespaces)

            child_results = ChildResults(
                self.process_children(node, current, None)
            )

            result = {}

            for processor, specific, generic in matching:
                key = self.result_key(processor)

                if (
                    required_namespaces is not None
                    and key not in required_namespaces
                ):
                    collect_result = False
                else:
                    collect_result = key in self.collect_keys

                specific_res = None

                specific_requires = (
                    self.requires_child_response(specific)
                    if specific is not None
                    else False
                )

                generic_requires = (
                    self.requires_child_response(generic)
                    if generic is not None
                    else False
                )

                if specific is not None:
                    specific_children = None

                    if specific_requires:
                        specific_children = self.calculate_children(
                            key,
                            child_results,
                            node,
                            visitor_name=getattr(specific, "__name__", type(specific).__name__),
                        )

                    specific_res = self.func_caller(
                        specific,
                        parent,
                        is_child,
                        specific_children,
                        self.derived_for(specific, getattr(processor, "namespace", None)),
                        node,
                    )

                if generic is not None:
                    generic_children = None

                    if generic_requires:
                        generic_children = self.calculate_children(
                            key,
                            child_results,
                            node,
                            visitor_name=getattr(generic, "__name__", type(generic).__name__),
                        )

                    generic_result = self.func_caller(
                        generic,
                        parent,
                        is_child,
                        generic_children,
                        self.derived_for(generic, getattr(processor, "namespace", None)),
                        node,
                    )

                    if specific is None:
                        specific_res = generic_result

                if collect_result:
                    result[key] = specific_res

            return result

        finally:
            if scoped:
                self.on_exit_scope(node)

            self.bucket = enclosing

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def call_processor_fn(self, name, *args):
        processors = self.processors
        lifecycle = self.lifecycle_processors

        if lifecycle:
            processors = (*processors, *lifecycle)

        for processor in processors:
            fn = getattr(processor, name, None)

            if fn is not None:
                fn(*args)

    def on_exit_scope(self, node):
        self.call_processor_fn("on_exit_scope", node)

    def on_enter_scope(self, node):
        self.call_processor_fn("on_enter_scope", node)

    def on_start(self):
        self.call_processor_fn("on_start")

    def on_end(self):
        self.call_processor_fn("on_end")

    def before_run(self, nodes):
        """Prepare roots before a :meth:`run` walk. Identity by default."""
        return nodes

    def walk(self, node, required_namespaces=None):
        """Traverse ``node`` as a root, in a bucket and a history of its own.

        Used by callers that drive one node at a time instead of a whole tree,
        for instance an engine processing symbols on demand. The running state
        of an enclosing :meth:`run` is put back untouched.
        """

        seen = self.seen
        bucket = self.bucket

        if seen is not None:
            self.seen = set()

        self.bucket = DerivedData({})

        try:
            self.visit(node, None, False, required_namespaces)

            return self.bucket
        finally:
            self.seen = seen
            self.bucket = bucket

    def evaluate(self, node, required_namespaces=None):
        """Walk one root bottom-up and return its result map.

        Like :meth:`walk`, but hands back the ``{result_key: value}``
        mapping instead of the derived-data bucket, so a single bottom-up
        computation over one root needs no side channel.
        """
        seen = self.seen
        bucket = self.bucket

        if seen is not None:
            self.seen = set()

        self.bucket = DerivedData({})

        try:
            return self.visit(node, None, False, required_namespaces)
        finally:
            self.seen = seen
            self.bucket = bucket

    def run(self, nodes):
        """Visit every root, then hand back the finisher's return.

        When a processor defines ``on_finished`` (only one may), results are
        not retained at all: the finisher owns whatever it needs from its
        own state and decides what :meth:`run` returns. Without a finisher,
        the per-root result maps are returned as a list.
        """
        nodes = self.before_run(nodes)
        self.on_start()

        try:
            if self.finisher is not None:
                for node in nodes:
                    self.visit(node)
            else:
                results = [self.visit(node) for node in nodes]
        finally:
            self.on_end()

        if self.finisher is not None:
            return self.finisher.on_finished()

        return results
