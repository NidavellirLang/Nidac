from .escape_analysis import EscapeAnalyzer
from .alias_analysis import AliasAnalyzer

ISOLATED_ANALYZERS = (EscapeAnalyzer, AliasAnalyzer)
