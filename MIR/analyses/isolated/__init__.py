from .escape_analysis import EscapeAnalyzer
from .alias_analysis import AliasAnalyzer

ISOLATED_ANALYZERS = (EscapeAnalyzer, AliasAnalyzer)

from .lifetime_analysis import TimelineScheduler as LifetimeAnalyzer

ISOLATED_ANALYZERS = ISOLATED_ANALYZERS + (LifetimeAnalyzer,)
