from .classes import CLASSES_PASS
from .memory import MEMORY_PASS

PRE_LOWERING_PASSES = (*CLASSES_PASS,)
POST_LOWERING_PASSES = (*MEMORY_PASS,)

__all__ = [
    "LOWERING_PASSES",
]
