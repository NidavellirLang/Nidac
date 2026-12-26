from dataclasses import fields

from utils import Walker, MultiWalker, iter_children
from ..result import MIRAnalyzerResult
from .isolated import PRE_ISOLATED_ANALYZERS, POST_ISOLATED_ANALYZERS
from .shared import PRE_SHARED_ANALYZERS, POST_SHARED_ANALYZERS


def result_merge(results):
    merged = MIRAnalyzerResult()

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

        self.processor_instances = tuple(cls(ctx) for cls in processors)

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
                        r, MIRAnalyzerResult
                    ), "WalkerContractError, finalize must return MIRAnalyzerResult"

                    results.append(r)

        return result_merge(results)


class IsolatedWalk(Walker):
    def __init__(self, ctx, processor):
        super().__init__()
        self.ctx = ctx

        self.processor_instance = processor(ctx)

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
            self.dispatch(node=mir, kind="MIR Analyzer visitors", optional=True)

        finalize = getattr(self.processor_instance, "finalize", None)

        if callable(finalize):
            return finalize()


class IsolatedWalker:
    def __init__(self, ctx, processors):
        self.ctx = ctx

        self.isolated_instances = [IsolatedWalk(ctx, cls) for cls in processors]

    def run(self, mirs):
        results = []
        for analyzer in self.isolated_instances:
            r = analyzer.run(mirs)
            if r is not None:
                assert isinstance(
                    r, MIRAnalyzerResult
                ), "WalkerContractError, finalize must return MIRAnalyzerResult"

                results.append(r)

        return results


class AnalyzeWalkers:
    def __init__(self, ctx):
        self.ctx = ctx

        # PRE
        self.pre_isolated_walker = IsolatedWalker(ctx, PRE_ISOLATED_ANALYZERS)
        self.pre_shared_walker = SharedWalker(ctx, PRE_SHARED_ANALYZERS)

        # POST
        self.post_isolated_walker = IsolatedWalker(ctx, POST_ISOLATED_ANALYZERS)
        self.post_shared_walker = SharedWalker(ctx, POST_SHARED_ANALYZERS)

    def pre_isolated(self, mirs):
        result = self.pre_isolated_walker.run(mirs)
        return result_merge(result)

    def post_isolated(self, mirs):
        result = self.post_isolated_walker.run(mirs)
        return result_merge(result)

    def pre_shared(self, mirs):
        result = self.pre_shared_walker.run(mirs)
        return result_merge(result)

    def post_shared(self, mirs):
        result = self.post_shared_walker.run(mirs)
        return result_merge(result)

    def pre_run(self, mirs):
        isole_result = self.pre_isolated(mirs)
        share_result = self.pre_shared_walker.run(mirs)
        return result_merge([isole_result, share_result])

    def post_run(self, mirs, pre_result):
        isole_result = self.post_isolated(mirs)
        share_result = self.post_shared_walker.run(mirs)
        return result_merge([isole_result, share_result, pre_result])
