from enum import auto, Enum


class EscapeState(Enum):
    NO_ESCAPE = auto()
    ESCAPES = auto()
    UNKNOWN = auto()
