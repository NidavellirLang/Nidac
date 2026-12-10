from enum import Enum


class MagicKind(Enum):
    INITIALIZER = "__init__"

    @classmethod
    def find(cls, name):
        try:
            return cls(name)
        except ValueError:
            return None
