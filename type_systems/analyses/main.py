from dataclasses import fields

from utils import Walker, MultiWalker, iter_children
from ..result import TypeAnalyzerResult
from .analyze import AnalyzerConfig


def result_merge(results):
    merged = TypeAnalyzerResult()

    for result in results:
        for field in fields(merged):
            value = getattr(result, field.name)

            if value is None:
                continue

            assert (
                getattr(merged, field.name) is None
            ), f"Duplicate result field: {field.name}"

            setattr(merged, field.name, value)

    return merged


class SharedWalker(MultiWalker):
    def __init__(self, ctx, processors):
        super().__init__()
        self.ctx = ctx

        self.processor_instances = tuple(
            cls(self.ctx) if isinstance(cls, type) else cls for cls in processors
        )
        self.results_by_cls = {}

    def _targets(self):
        return self.processor_instances

    def on_dispatch_end(self, node, kind="node", optional=False):
        """Descend into ``node``'s children after its handlers have run."""

        if getattr(type(node), "__iter_child__", True) is False:
            return

        for _, child in iter_children(node):
            if isinstance(child, list):
                for item in child:
                    self.dispatch(item, kind=kind, optional=optional)
            elif isinstance(child, dict):
                for item in child.values():
                    self.dispatch(item, kind=kind, optional=optional)
            elif child is not None:
                self.dispatch(child, kind=kind, optional=optional)

    def enter_scope(self, node):
        for instance in self.processor_instances:
            enter_scope = getattr(instance, "enter_scope", None)

            if callable(enter_scope):
                enter_scope(node)

    def exit_scope(self, node):
        for target in self.processor_instances:
            exit_ = getattr(target, "exit_scope", None)

            if callable(exit_):
                exit_(node)

    def run(self, symbols):
        for target in self.processor_instances:
            on_start = getattr(target, "on_start", None)

            if callable(on_start):
                on_start()

        for sym in symbols:
            self.dispatch(node=sym, kind="Semantic symbol visitors", optional=True)

        results = []

        for target in self.processor_instances:
            finalize = getattr(target, "finalize", None)

            if callable(finalize):
                r = finalize()
                if r is not None:
                    assert isinstance(
                        r, TypeAnalyzerResult
                    ), "WalkerContractError, finalize must return TypeAnalyzerResult"

                    self.results_by_cls[type(target)] = r
                    results.append(r)

        return result_merge(results)


class IsolatedWalk(Walker):
    def __init__(self, ctx, processor):
        super().__init__()
        self.ctx = ctx

        self.processor_instance = (
            processor(ctx) if isinstance(processor, type) else processor
        )

    def _targets(self):
        return (self.processor_instance,)

    def on_dispatch_end(self, node, kind="node", optional=False):
        """Descend into ``node``'s children after its handlers have run."""

        if getattr(type(node), "__iter_child__", True) is False:
            return

        for _, child in iter_children(node):
            if isinstance(child, list):
                for item in child:
                    self.dispatch(item, kind=kind, optional=optional)
            elif isinstance(child, dict):
                for item in child.values():
                    self.dispatch(item, kind=kind, optional=optional)
            elif child is not None:
                self.dispatch(child, kind=kind, optional=optional)

    def enter_scope(self, node):
        enter_scope = getattr(self.processor_instance, "enter_scope", None)

        if callable(enter_scope):
            enter_scope(node)

    def exit_scope(self, node):
        exit_ = getattr(self.processor_instance, "exit_scope", None)

        if callable(exit_):
            exit_(node)

    def run(self, mirs):
        on_start = getattr(self.processor_instance, "on_start", None)

        if callable(on_start):
            on_start()

        for mir in mirs:
            self.dispatch(node=mir, kind="Type analyzer visitors", optional=True)

        finalize = getattr(self.processor_instance, "finalize", None)

        if callable(finalize):
            return finalize()


class AnalyzeWalkers:
    def __init__(self, ctx):
        self.ctx = ctx

    @staticmethod
    def _normalize(analyzers):
        normalized = []

        for analyzer in analyzers:
            use_cache = False

            if isinstance(analyzer, AnalyzerConfig):
                use_cache = analyzer.cache
                analyzer = analyzer.analyzer

            cls = analyzer if isinstance(analyzer, type) else type(analyzer)
            normalized.append((cls, analyzer, use_cache))

        return normalized

    @staticmethod
    def _cached_result(cls, use_cache, cache):
        if use_cache and cls in cache:
            return cache[cls]

        return None

    def _run_shared(self, analyzers, mirs, cache):
        pending = []
        results = []

        for cls, analyzer, use_cache in analyzers:
            cached = self._cached_result(cls, use_cache, cache)

            if cached is not None:
                results.append(cached)
            else:
                pending.append((cls, analyzer, use_cache))

        if not pending:
            return results

        walker = SharedWalker(
            self.ctx,
            [analyzer for _, analyzer, _ in pending],
        )

        results.append(walker.run(mirs))

        for cls, _, use_cache in pending:
            if use_cache and cls in walker.results_by_cls:
                cache[cls] = walker.results_by_cls[cls]

        return results

    def _run_isolated(self, analyzers, mirs, cache):
        results = []

        for cls, analyzer, use_cache in analyzers:
            cached = self._cached_result(cls, use_cache, cache)

            if cached is not None:
                results.append(cached)
                continue

            result = IsolatedWalk(self.ctx, analyzer).run(mirs)

            if result is None:
                continue

            assert isinstance(
                result, TypeAnalyzerResult
            ), "WalkerContractError, finalize must return TypeAnalyzerResult"

            if use_cache:
                cache[cls] = result

            results.append(result)

        return results

    def run_analyze(self, shared_analyzers, isolated_analyzers, mirs, cache=None):
        if cache is None:
            cache = {}

        nodes = {}
        deps = {}

        def add(analyzer, kind):
            cls, analyzer_obj, use_cache = self._normalize([analyzer])[0]

            existing = nodes.get(cls)

            if existing is not None:
                if use_cache:
                    existing[2] = True

                return cls

            nodes[cls] = [cls, analyzer_obj, use_cache, kind]
            deps[cls] = []

            for dep in getattr(cls, "_shared_analyzers", ()):
                deps[cls].append(add(dep, "shared"))

            for dep in getattr(cls, "_isolated_analyzers", ()):
                deps[cls].append(add(dep, "isolated"))

            return cls

        for analyzer in shared_analyzers:
            add(analyzer, "shared")

        for analyzer in isolated_analyzers:
            add(analyzer, "isolated")

        results = []
        done = set()
        remaining = dict(nodes)

        while remaining:
            layer = [
                entry
                for cls, entry in remaining.items()
                if all(dep in done for dep in deps[cls])
            ]

            if not layer:
                names = ", ".join(cls.__name__ for cls in remaining)
                raise ValueError(f"Cyclic analyzer dependencies: {names}")

            layer_results = self._run_shared(
                [
                    (cls, analyzer, use_cache)
                    for cls, analyzer, use_cache, kind in layer
                    if kind == "shared"
                ],
                mirs,
                cache,
            )
            layer_results.extend(
                self._run_isolated(
                    [
                        (cls, analyzer, use_cache)
                        for cls, analyzer, use_cache, kind in layer
                        if kind == "isolated"
                    ],
                    mirs,
                    cache,
                )
            )

            results.extend(layer_results)

            if layer_results:
                self.ctx["type_analyze_result"] = result_merge(results)

            for cls, _analyzer, _use_cache, _kind in layer:
                done.add(cls)
                del remaining[cls]

        return result_merge(results)
