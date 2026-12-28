from .escape_analysis import EscapeAnalyzer

ISOLATED_ANALYZERS = (EscapeAnalyzer,)

from .lifetime_analysis import TimelineScheduler as LifetimeAnalyzer

ISOLATED_ANALYZERS = ISOLATED_ANALYZERS + (LifetimeAnalyzer,)
