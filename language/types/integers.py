class Infinity:
    def __repr__(self):
        return "∞ (Nida_Infinity)"


class IntegerRanges:
    SIZES = (1, 2, 4, 8)

    @classmethod
    def get(cls, bits: int, signed: bool):
        if signed:
            return -(1 << (bits - 1)), (1 << (bits - 1)) - 1

        return 0, (1 << bits) - 1

    @classmethod
    def infer(cls, min_val: int, max_val: int):
        signed = min_val < 0

        for byte_size in cls.SIZES:
            lower, upper = cls.get(byte_size * 8, signed)

            if min_val >= lower and max_val <= upper:
                return signed, byte_size

        return signed, Infinity
