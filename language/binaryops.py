from enum import Enum, auto


class BinaryOp(Enum):
    ADD = auto()  # +
    SUB = auto()  # -
    MUL = auto()  # *
    DIV = auto()  # /
    MOD = auto()  # %

    IS = auto()  # is
    IS_NOT = auto()  # is not

    IN = auto()  # in
    NOT_IN = auto()  # not in

    EQ = auto()  # ==
    NOT_EQ = auto()  # !=
    LT = auto()  # <
    GT = auto()  # >
    LT_EQ = auto()  # <=
    GT_EQ = auto()  # >=

    AND = auto()  # and
    OR = auto()  # or

    @classmethod
    def compare_ops(cls):
        return (
            cls.IS,
            cls.IS_NOT,
            cls.IN,
            cls.NOT_IN,
            cls.EQ,
            cls.NOT_EQ,
            cls.LT,
            cls.GT,
            cls.LT_EQ,
            cls.GT_EQ,
        )


class UnaryOp(Enum):
    POS = auto()  # +
    NEG = auto()  # -
    NOT = auto()  # not
    INVERT = auto()  # ~
