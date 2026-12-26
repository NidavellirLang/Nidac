from .escape_analysis import EscapeAnalyzer

PRE_ISOLATED_ANALYZERS = ()
POST_ISOLATED_ANALYZERS = (EscapeAnalyzer,)
