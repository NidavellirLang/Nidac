from .analyzer import ANALYZERS
from .passer import PASSERS

DEFAULT_PASSES = (*ANALYZERS, *PASSERS)
