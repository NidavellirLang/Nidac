from enum import Enum, auto


class MemoryPreference(Enum):
    DEFAULT = auto()
    STACK = auto()
    HEAP = auto()
