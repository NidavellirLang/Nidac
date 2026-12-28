from types import MappingProxyType

from .escape_keys import Frame, EscapeEquality
from language.states.escape import EscapeState
from language.magics import MagicKind
from language.types import *

from ...mirs import *
from ...result import EscapeResult, MIRAnalyzerResult
from ..analyze import require_analyzer
from .escape_analysis import EscapeAnalyzer
from ..shared.use_def_analysis import UseDefAnalyzer


class LifetimeAnalysis:
    def __init__(self, usedef):
        self.usedef = usedef

    def visit_VariableMIR(self, node):
        pass


@require_analyzer((UseDefAnalyzer, EscapeAnalyzer))
class TimelineScheduler:
    def __init__(self, ctx):
        self.ctx = ctx
        self.analyze_result = ctx["mir_analyze_result"]
        self.escape = self.analyze_result.escape
        self.usedef = self.analyze_result.usedef

    def visit_VariableMIR(self, node):
        pass
