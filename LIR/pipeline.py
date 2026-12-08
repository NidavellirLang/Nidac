from .analyzer import get_analyzers
from .passer import get_passers

DEFAULT_PASSES = (*get_analyzers(), *get_passers())
