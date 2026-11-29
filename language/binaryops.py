from enum import Enum, auto


class BinaryOp(Enum):
    ADD = auto()  # +
    SUB = auto()  # -
    MUL = auto()  # *
    DIV = auto()  # /
    MOD = auto()  # %

    IS = auto()  # is
    IS_NOT = auto()  # is not

    EQ = auto()  # ==
    NOT_EQ = auto()  # !=
    LT = auto()  # <
    GT = auto()  # >
    LT_EQ = auto()  # <=
    GT_EQ = auto()  # >=

    AND = auto()  # and
    OR = auto()  # or


class UnaryOp(Enum):
    POS = auto()  # +
    NEG = auto()  # -
    NOT = auto()  # not
    INVERT = auto()  # ~
