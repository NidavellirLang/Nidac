from .binding import BindingAnalyzer
from .mutation_effect import MutationEffectAnalyzer

AST_BOTTOM_UP_ANALYZERS = (BindingAnalyzer,)

SYMBOL_WALK_ANALYZERS = (MutationEffectAnalyzer,)
