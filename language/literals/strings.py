import unicodedata

_SIMPLE_ESCAPES = {
    "\\": "\\",
    "'": "'",
    '"': '"',
    "a": "\a",
    "b": "\b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "v": "\v",
}


class StringDecodeError(ValueError):
    pass


class StringLiteralDecoder:
    @classmethod
    def decode(cls, literal: str) -> str:
        if not isinstance(literal, str):
            raise TypeError("String literal must be str")

        prefix, quote, body = cls._parse_literal(literal)

        if "b" in prefix or "f" in prefix:
            raise StringDecodeError("Bytes and f-strings are not supported")

        if "r" in prefix:
            return body

        return cls._decode_escapes(body)

    @staticmethod
    def _parse_literal(literal: str) -> tuple[str, str, str]:
        i = 0

        while i < len(literal) and literal[i].isalpha():
            i += 1

        prefix = literal[:i].lower()
        allowed = {"", "r", "u", "ur", "ru"}

        if prefix not in allowed:
            raise StringDecodeError(f"Unsupported string prefix: {prefix!r}")

        quote_start = i

        if literal[i : i + 3] in ('"""', "'''"):
            quote = literal[i : i + 3]
            i += 3
        elif i < len(literal) and literal[i] in ('"', "'"):
            quote = literal[i]
            i += 1
        else:
            raise StringDecodeError("Invalid string literal")

        if not literal.endswith(quote):
            raise StringDecodeError("Unterminated string literal")

        body = literal[i : -len(quote)]

        if not quote.startswith('"""') and not quote.startswith("'''"):
            if "\n" in body or "\r" in body:
                raise StringDecodeError("Newline in single-quoted string")

        return prefix, quote, body

    @classmethod
    def _decode_escapes(cls, value: str) -> str:
        result = []
        i = 0
        length = len(value)

        while i < length:
            char = value[i]

            if char != "\\":
                result.append(char)
                i += 1
                continue

            i += 1

            if i >= length:
                # Python permits a trailing backslash only in raw
                # strings, which have already been handled.
                raise StringDecodeError("Trailing backslash in string literal")

            escape = value[i]

            if escape in _SIMPLE_ESCAPES:
                result.append(_SIMPLE_ESCAPES[escape])
                i += 1
                continue

            if escape == "\n":
                i += 1
                continue

            if escape == "\r":
                i += 1
                if i < length and value[i] == "\n":
                    i += 1
                continue

            if escape in "01234567":
                end = i + 1

                while end < length and end < i + 3 and value[end] in "01234567":
                    end += 1

                result.append(chr(int(value[i:end], 8)))
                i = end
                continue

            if escape == "x":
                result.append(chr(cls._read_hex(value, i + 1, 2)))
                i += 3
                continue

            if escape == "u":
                result.append(chr(cls._read_hex(value, i + 1, 4)))
                i += 5
                continue

            if escape == "U":
                codepoint = cls._read_hex(value, i + 1, 8)

                if codepoint > 0x10FFFF:
                    raise StringDecodeError("Unicode code point out of range")

                result.append(chr(codepoint))
                i += 9
                continue

            if escape == "N":
                result.append(cls._read_unicode_name(value, i + 1))
                i = cls._unicode_name_end(value, i + 1)
                continue

            # Python preserves unrecognized escapes.
            result.append("\\")
            result.append(escape)
            i += 1

        return "".join(result)

    @staticmethod
    def _read_hex(value: str, start: int, count: int) -> int:
        end = start + count
        digits = value[start:end]

        if len(digits) != count:
            raise StringDecodeError("Incomplete hexadecimal escape")

        try:
            return int(digits, 16)
        except ValueError:
            raise StringDecodeError("Invalid hexadecimal escape") from None

    @staticmethod
    def _unicode_name_end(value: str, start: int) -> int:
        if start >= len(value) or value[start] != "{":
            raise StringDecodeError("Invalid Unicode name escape")

        end = value.find("}", start + 1)

        if end < 0:
            raise StringDecodeError("Unterminated Unicode name escape")

        return end + 1

    @classmethod
    def _read_unicode_name(cls, value: str, start: int) -> str:
        end = cls._unicode_name_end(value, start)
        name = value[start + 1 : end - 1]

        if not name:
            raise StringDecodeError("Empty Unicode character name")

        try:
            return unicodedata.lookup(name)
        except KeyError:
            raise StringDecodeError(f"Unknown Unicode character name: {name}") from None
