from .alloc import AllocationPass
from .dealloc import DeallocationPass

MEMORY_PASS = (AllocationPass, DeallocationPass)

__all__ = ["MEMORY_PASS"]
