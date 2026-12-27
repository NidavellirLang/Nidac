from .classes import CLASSES_PASS
from .memory import MEMORY_PASS

LOWERING_PASSES = (
    *CLASSES_PASS,
    *MEMORY_PASS,
)

__all__ = [
    "LOWERING_PASSES",
]
