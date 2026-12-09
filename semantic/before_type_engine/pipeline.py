from .analyzers import ANALYZERS
from .checks import CHECKS
from .symbol_tree import SYMBOL_VISITORS

DEFAULT_VISITORS = (*SYMBOL_VISITORS, *ANALYZERS, *CHECKS)
