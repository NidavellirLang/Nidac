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

#: Per-node-type caches: child specs, node-ness and processor child-requests
#: depend only on the type, so they are resolved once instead of per node.
_CHILD_SPEC_CACHE: dict[type, tuple] = {}
_NODE_TYPE_CACHE: dict[type, bool] = {}
_REQUESTS_CACHE: dict[type, bool] = {}
_SCOPE_CACHE: dict[type, bool] = {}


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

        namespaces = self._namespaces

        if namespace not in namespaces:
            namespaces[namespace] = {}

        return DerivedData(namespaces, namespace)

    def accumulate(self, name, *values):
        """Append values under ``name``, creating the list on first write."""

        store = self._store()
        bucket = store.get(name)

        if bucket is None:
            bucket = store[name] = []

        bucket.extend(values)

    def _store(self):
        namespaces = self._namespaces
        store = namespaces.get(self._namespace)

        if store is None:
            store = namespaces[self._namespace] = {}

        return store

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)

        store = self._store()
        bucket = store.get(name)

        if bucket is None:
            bucket = store[name] = []

        return bucket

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


def _raise_missing(namespace, child_name, node, fn, visitor_name):
    node_info = ""

    if node is not None:
        node_type = type(node).__name__
        node_id = getattr(node, "node_id", None)
        node_id_info = f"(node_id={node_id})" if node_id is not None else ""
        node_info = f" while visiting node {node_type} {node_id_info}".strip()

    if visitor_name is None and fn is not None:
        visitor_name = getattr(fn, "__name__", type(fn).__name__)

    visitor_info = ""

    if visitor_name is not None:
        visitor_info = f" by visitor {visitor_name}"

    raise NidavellirInternalError(
        f"Visitor {namespace!r}{visitor_info} did not produce a result "
        f"for child '{child_name}'{node_info}"
    )


def is_node(value):
    """Whether a child field value should be traversed as a node.

    Layer agnostic: any object declaring ``__children__`` or built as a
    dataclass counts as a node, everything else is a plain value.
    """

    node_type = type(value)
    cached = _NODE_TYPE_CACHE.get(node_type)

    if cached is None:
        cached = hasattr(value, "__children__") or is_dataclass(node_type)
        _NODE_TYPE_CACHE[node_type] = cached

    return cached


def iter_children(node):
    """Yield ``(field_name, child_or_child_list)`` for a node's children.

    Missing fields are skipped, ``None`` is skipped when the field is declared
    optional and rejected otherwise. Nodes without ``__children__`` simply
    yield nothing.
    """

    node_type = type(node)
    specs = _CHILD_SPEC_CACHE.get(node_type)

    if specs is None:
        specs = tuple(
            _child_spec(spec) for spec in getattr(node_type, "__children__", ())
        )
        _CHILD_SPEC_CACHE[node_type] = specs

    for name, optional in specs:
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
            yield name, {key: item for key, item in value.items() if is_node(item)}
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
        "_dispatch_cache",
        "_plan_cache",
        "_hook_cache",
        "_compiled",
        "_vis",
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
        #: Per-node-type dispatch tables, built lazily by :meth:`_dispatch_for`.
        self._dispatch_cache = {}
        #: Per-node-type walk plans (scope flag, child specs, call specs),
        #: built lazily by :meth:`_plan_for`; everything ``visit`` needs per
        #: node that depends only on the node type.
        self._plan_cache = {}
        #: Bound ``on_*`` hooks per hook name, resolved once.
        self._hook_cache = {}
        #: Generated per-type ``visit`` functions, by node type.
        self._compiled = {}
        #: Child-facing view of the same: visitor, or False for plain values.
        self._vis = {}

        self.init_processors(
            self.PROCESSORS if processors is None else processors,
        )

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------

    def init_processors(self, processors):
        self._dispatch_cache = {}
        self._plan_cache = {}
        self._hook_cache = {}
        self._compiled = {}
        self._vis = {}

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
            processor_type = type(processor)
            cached = _REQUESTS_CACHE.get(processor_type)

            if cached is not None:
                return cached

            result = any(
                callable(fn)
                and getattr(getattr(fn, "__func__", fn), "__req_children__", False)
                for name in dir(processor)
                for fn in (getattr(processor, name, None),)
            )
            _REQUESTS_CACHE[processor_type] = result

            return result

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
        node_type = type(node)
        cached = _SCOPE_CACHE.get(node_type)

        if cached is None:
            cached = bool(getattr(node, "__scope__", False))
            _SCOPE_CACHE[node_type] = cached

        return cached

    def requires_child_response(self, fn):
        return getattr(fn, "__req_children__", False)

    @staticmethod
    def _fn_flags(fn):
        """The ``v_args`` flags of ``fn`` as ``(parent, is_child, childs, derived)``."""

        if fn is None:
            return (False, False, False, False)

        func = getattr(fn, "__func__", fn)

        return (
            getattr(func, "__parent__", False),
            getattr(func, "__is_child__", False),
            getattr(func, "__req_children__", False),
            getattr(func, "__derived_data__", False),
        )

    def _dispatch_for(self, node):
        """Dispatch entries for ``node``'s type, built once and cached.

        Each entry is ``(processor, key, specific, specific_flags, generic,
        generic_flags, namespace)``; everything ``visit`` looks up per node
        (visit name, targets, handler functions, flags, result key) depends
        only on the node type and the fixed processor list.
        """

        node_type = type(node)
        entries = self._dispatch_cache.get(node_type)

        if entries is not None:
            return entries

        name = self.visit_name(node)
        entries = []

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

            entries.append(
                (
                    processor,
                    self.result_key(processor),
                    specific,
                    self._fn_flags(specific),
                    generic,
                    self._fn_flags(generic),
                    getattr(processor, "namespace", None),
                )
            )

        self._dispatch_cache[node_type] = entries

        return entries

    def get_matching_processors(self, node):
        return [
            (processor, specific, generic)
            for processor, _key, specific, _sf, generic, _gf, _ns in self._dispatch_for(
                node
            )
        ]

    def requires_derived(self, fn):
        return getattr(fn, "__derived_data__", False)

    def derived_for(self, fn, namespace):
        """The namespace-scoped bucket handed to ``fn``."""

        if not self.requires_derived(fn):
            return None

        return self.bucket.for_namespace(namespace)

    def func_caller(
        self, fn, flags, parent, is_child, children_response, derived_data, *args
    ):
        """Generic handler call. Kept for subclasses; ``visit`` no longer goes
        through it (see :meth:`_invoke`)."""

        kw = {}

        if flags[0]:
            kw["parent"] = parent

        if flags[1]:
            kw["is_child"] = is_child

        if flags[2]:
            kw["childs"] = children_response

        if flags[3]:
            kw["derived"] = derived_data

        return fn(*args, **kw)

    # ------------------------------------------------------------------
    # Child result handling
    # ------------------------------------------------------------------

    def process_children(self, node, parent, required_namespaces, collect=True):
        """Standalone child walk, equivalent to the loop inlined in ``visit``.

        ``visit`` does not call this any more (the extra Python frame per node
        cost time and halved the usable recursion depth); it remains for
        callers that drive children by hand.
        """

        visit = self.visit
        child_results = {}

        for name, child in iter_children(node):
            if isinstance(child, list):
                result = [
                    visit(item, parent, True, required_namespaces) for item in child
                ]
            elif isinstance(child, dict):
                result = _DictResults(
                    {
                        key: visit(item, parent, True, required_namespaces)
                        for key, item in child.items()
                    }
                )
            else:
                result = visit(child, parent, True, required_namespaces)

            if collect:
                child_results[name] = result

        return child_results

    def calculate_children(
        self, namespace, children_response, node=None, visitor_name=None
    ):
        return self._build_child_results(
            namespace, children_response, node, visitor_name=visitor_name
        )

    def _build_child_results(self, namespace, data, node, fn=None, visitor_name=None):
        """Pick ``namespace``'s value out of every child result.

        Takes the raw ``{field: result | [results] | _DictResults}`` mapping;
        the visitor name for the error message is only derived when a result
        is actually missing.
        """

        final = {}

        for child_name, child_response in data.items():
            if isinstance(child_response, _DictResults):
                response = {}

                for key, item in child_response.items():
                    value = item.get(namespace)

                    if value is None:
                        _raise_missing(namespace, child_name, node, fn, visitor_name)

                    response[key] = value

                final[child_name] = response
            elif isinstance(child_response, list):
                response = []

                for item in child_response:
                    value = item.get(namespace)

                    if value is None:
                        _raise_missing(namespace, child_name, node, fn, visitor_name)

                    response.append(value)

                final[child_name] = response
            else:
                value = child_response.get(namespace)

                if value is None:
                    _raise_missing(namespace, child_name, node, fn, visitor_name)

                final[child_name] = value

        return ChildResults(final)

    # ------------------------------------------------------------------
    # Core walk
    # ------------------------------------------------------------------

    def _plan_for(self, node):
        """Everything ``visit`` needs for ``node``'s type, built once.

        ``(scoped, child_specs, needs_childs, entries)`` where each entry is
        ``(key, collected, namespace, specific_call, generic_call)`` and a call
        is ``None`` or ``(fn, simple, parent, is_child, childs, derived)``;
        ``simple`` handlers take no ``v_args`` extras and are called as
        ``fn(node)``.
        """

        node_type = type(node)

        specs = _CHILD_SPEC_CACHE.get(node_type)

        if specs is None:
            specs = tuple(
                _child_spec(spec) for spec in getattr(node_type, "__children__", ())
            )
            _CHILD_SPEC_CACHE[node_type] = specs

        collect_keys = self.collect_keys
        needs_childs = False
        entries = []

        def call_spec(fn, flags):
            if fn is None:
                return None

            return (fn, not any(flags), *flags)

        for (
            _p,
            key,
            specific,
            s_flags,
            generic,
            g_flags,
            namespace,
        ) in self._dispatch_for(node):
            if s_flags[2] or g_flags[2]:
                needs_childs = True

            entries.append(
                (
                    key,
                    key in collect_keys,
                    namespace,
                    call_spec(specific, s_flags),
                    call_spec(generic, g_flags),
                )
            )

        plan = (bool(self.is_scope(node)), specs, needs_childs, tuple(entries))
        self._plan_cache[node_type] = plan

        return plan

    def _resolve(self, node):
        """Child-facing lookup: the compiled visitor of ``node``'s type, or
        ``False`` when values of that type are plain data, not nodes."""

        node_type = type(node)

        if not is_node(node):
            self._vis[node_type] = False

            return False

        visitor = self._compiled.get(node_type)

        if visitor is None:
            visitor = self._compile_for(node)

        self._vis[node_type] = visitor

        return visitor

    def _compile_for(self, node):
        """Generate the ``visit`` function specialised for ``node``'s type.

        The per-type plan (child fields, handlers, flags) is baked into
        straight-line source: no spec loop, no flag tests, no tuple unpacking
        at run time. Handlers, keys and namespaces are bound as closure
        constants. Semantics follow the generic algorithm exactly: children
        are visited field by field in declaration order, then every processor
        runs in registration order.
        """

        node_type = type(node)
        scoped, specs, needs_childs, entries = self._plan_for(node)
        tname = node_type.__name__
        consts = {}

        def const(prefix, value):
            name = f"{prefix}{len(consts)}"
            consts[name] = value

            return name

        body = []

        def emit(indent, text):
            body.append("    " * indent + text)

        if needs_childs:
            emit(0, "child_data = {}")

        if specs:
            emit(0, "current = Parent(node, parent)")

        for name, optional in specs:
            field_name = repr(name)

            emit(0, f"value = getattr(node, {field_name}, MISSING)")

            if optional:
                emit(0, "if value is not MISSING and value is not None:")
                first = "if"
            else:
                emit(0, "if value is not MISSING:")
                emit(1, "if value is None:")
                emit(2, f"raise ValueError({f'{tname}.{name} cannot be None'!r})")
                first = "elif"

            emit(1, f"{first} isinstance(value, list):")

            if needs_childs:
                emit(2, "res = []")

            emit(2, "for item in value:")
            emit(3, "f = vis_get(type(item))")
            emit(3, "if f is None:")
            emit(4, "f = resolve(item)")
            emit(3, "if f:")
            emit(
                4,
                (
                    "res.append(f(item, current, True, None))"
                    if needs_childs
                    else "f(item, current, True, None)"
                ),
            )

            if needs_childs:
                emit(2, f"child_data[{field_name}] = res")

            emit(1, "elif isinstance(value, dict):")

            if needs_childs:
                emit(2, "res = _DictResults()")
                emit(2, "for key, item in value.items():")
            else:
                emit(2, "for item in value.values():")

            emit(3, "f = vis_get(type(item))")
            emit(3, "if f is None:")
            emit(4, "f = resolve(item)")
            emit(3, "if f:")
            emit(
                4,
                (
                    "res[key] = f(item, current, True, None)"
                    if needs_childs
                    else "f(item, current, True, None)"
                ),
            )

            if needs_childs:
                emit(2, f"child_data[{field_name}] = res")

            emit(1, "else:")
            emit(2, "f = vis_get(type(value))")
            emit(2, "if f is None:")
            emit(3, "f = resolve(value)")
            emit(2, "if not f:")
            message = f"Invalid child field: {tname}.{name}, "
            message = message.replace("{", "{{").replace("}", "}}") + "{value}"
            emit(3, f"raise TypeError(f{message!r})")
            emit(
                2,
                (
                    f"child_data[{field_name}] = f(value, current, True, None)"
                    if needs_childs
                    else "f(value, current, True, None)"
                ),
            )

        def call_expr(call, key_const, ns_const):
            fn, simple, want_parent, want_is_child, want_childs, want_derived = call
            fn_const = const("F", fn)

            if simple:
                return f"{fn_const}(node)"

            args = ["node"]

            if want_parent:
                args.append("parent=parent")

            if want_is_child:
                args.append("is_child=is_child")

            if want_childs:
                args.append(f"childs=build({key_const}, child_data, node, {fn_const})")

            if want_derived:
                args.append(f"derived=self.bucket.for_namespace({ns_const})")

            return f"{fn_const}({', '.join(args)})"

        emit(0, "result = {}")

        for key, collected, namespace, specific, generic in entries:
            key_const = const("K", key)
            ns_const = const("NS", namespace)
            value_expr = None

            if specific is not None:
                value_expr = call_expr(specific, key_const, ns_const)

                if generic is not None:
                    emit(0, f"res = {value_expr}")
                    emit(0, call_expr(generic, key_const, ns_const))
                    value_expr = "res"
            else:
                value_expr = call_expr(generic, key_const, ns_const)

            if collected:
                emit(0, f"res = {value_expr}")
                emit(0, f"if req is None or {key_const} in req:")
                emit(1, f"result[{key_const}] = res")
            elif value_expr != "res":
                emit(0, value_expr)

        emit(0, "return result")

        head = [
            "def visit_node(node, parent, is_child, req):",
            "    seen = self.seen",
            "    if seen is not None:",
            "        node_id = id(node)",
            "        if node_id in seen:",
            "            return {}",
            "        seen.add(node_id)",
        ]

        if scoped:
            head += [
                "    enclosing = self.bucket",
                "    self.on_enter_scope(node)",
                "    self.bucket = DerivedData({})",
                "    try:",
                *("        " + line for line in body),
                "    finally:",
                "        self.on_exit_scope(node)",
                "        self.bucket = enclosing",
            ]
        else:
            head += ["    " + line for line in body]

        params = ", ".join(
            [
                "self",
                "vis_get",
                "resolve",
                "build",
                "MISSING",
                "Parent",
                "DerivedData",
                "_DictResults",
                *consts,
            ]
        )
        source = (
            f"def factory({params}):\n"
            + "\n".join("    " + line for line in head)
            + "\n    return visit_node\n"
        )

        namespace = {}
        exec(compile(source, f"<traversal visit {tname}>", "exec"), {}, namespace)

        visitor = namespace["factory"](
            self,
            self._vis.get,
            self._resolve,
            self._build_child_results,
            _MISSING,
            Parent,
            DerivedData,
            _DictResults,
            *consts.values(),
        )

        self._compiled[node_type] = visitor

        return visitor

    def visit(self, node, parent=None, is_child=False, required_namespaces=None):
        visitor = self._compiled.get(type(node))

        if visitor is None:
            visitor = self._compile_for(node)

        return visitor(node, parent, is_child, required_namespaces)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def call_processor_fn(self, name, *args):
        hooks = self._hook_cache.get(name)

        if hooks is None:
            hooks = tuple(
                fn
                for processor in (*self.processors, *self.lifecycle_processors)
                for fn in (getattr(processor, name, None),)
                if fn is not None
            )
            self._hook_cache[name] = hooks

        for fn in hooks:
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
