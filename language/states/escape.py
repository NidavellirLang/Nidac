from enum import auto, Enum


class EscapeState(Enum):
    NO_ESCAPE = auto()
    ESCAPES = auto()
    UNKNOWN = auto()
    RISKED_UNKNOWN = auto()

    @classmethod
    def merge(cls, left, right):
        if left is right:
            return left

        if left is cls.UNKNOWN:
            return right

        if right is cls.UNKNOWN:
            return left

        if cls.ESCAPES in (left, right):
            return cls.ESCAPES

        if cls.RISKED_UNKNOWN in (left, right):
            return cls.RISKED_UNKNOWN

        return cls.NO_ESCAPE
