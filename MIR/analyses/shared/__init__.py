from .declaration_analyzer import DeclarationAnalyzer
from .use_def_analysis import UseDefAnalyzer

SHARED_ANALYZERS = (DeclarationAnalyzer, UseDefAnalyzer)
