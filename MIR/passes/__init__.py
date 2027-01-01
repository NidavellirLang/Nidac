from .lowering import LOWERING_PASSES
from .controlflow import CONTROLFLOW_PASSES

PASSES = (*LOWERING_PASSES, *CONTROLFLOW_PASSES)
__all__ = [
    "PASSES",
]
