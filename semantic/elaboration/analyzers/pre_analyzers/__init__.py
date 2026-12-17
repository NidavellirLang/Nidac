from .base import PreAnalyzerBase
from .capture_effects import CaptureAnalyzer
from .function_registration import FunctionRegistrationAnalyzer
from .global_effects import GlobalEffectAnalayzer


PRE_ANALYZERS = (
    PreAnalyzerBase,
    FunctionRegistrationAnalyzer,
    GlobalEffectAnalayzer,
    CaptureAnalyzer,
)
