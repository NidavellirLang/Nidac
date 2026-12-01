from .analyzer import get_analyzers
from .lowerer import get_lowers
from .passer import get_passers

DEFAULT_LOWERS = (*get_lowers(),)
DEFAULT_PASSES = (*get_analyzers(), *get_passers())
