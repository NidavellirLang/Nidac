from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class AnalyzerConfig:
    analyzer: type
    cache: bool = False


def add_analyzer_to_class(shared, isolated, analyzer):
    from .isolated import ISOLATED_ANALYZERS
    from .shared import SHARED_ANALYZERS

    if not isinstance(analyzer, AnalyzerConfig):
        analyzer = AnalyzerConfig(analyzer)

    if analyzer.analyzer in SHARED_ANALYZERS:
        target = shared
    elif analyzer.analyzer in ISOLATED_ANALYZERS:
        target = isolated
    else:
        raise ValueError(f"Analyzer {analyzer.analyzer.__name__} is not registered")

    if analyzer not in target:
        target.append(analyzer)


def require_analyzer(analyzers):
    def decorator(cls):
        if "_shared_analyzers" not in cls.__dict__:
            cls._shared_analyzers = []

        if "_isolated_analyzers" not in cls.__dict__:
            cls._isolated_analyzers = []

        if not isinstance(analyzers, tuple):
            items = (analyzers,)
        else:
            items = analyzers

        for analyzer in items:
            add_analyzer_to_class(
                cls._shared_analyzers,
                cls._isolated_analyzers,
                analyzer,
            )

        return cls

    return decorator
