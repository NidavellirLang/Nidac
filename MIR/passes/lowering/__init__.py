from .classes import CLASSES_PASS
from .collect_main import CollectMainPass
from .memory import MEMORY_PASS

LOWERING_PASSES = (
    *CLASSES_PASS,
    *MEMORY_PASS,
    CollectMainPass,
)

__all__ = [
    "LOWERING_PASSES",
]
