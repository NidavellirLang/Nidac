from utils.errors import Line, NidavellirSyntaxError

# Lark terminal names -> how a user would write/say them. Tokens missing
# here are internal noise and never shown.
_TOKEN_DISPLAY = {
    "COLON": "':'",
    "COMMA": "','",
    "LPAR": "'('",
    "RPAR": "')'",
    "LSQB": "'['",
    "RSQB": "']'",
    "DOT": "'.'",
    "AT": "'@'",
    "ADD": "'+'",
    "SUB": "'-'",
    "MUL": "'*'",
    "DIV": "'/'",
    "MOD": "'%'",
    "EQ": "'=='",
    "NE": "'!='",
    "LT": "'<'",
    "GT": "'>'",
    "LE": "'<='",
    "GE": "'>='",
    "ASSIGN": "'='",
    "AND": "and",
    "OR": "or",
    "IS": "is",
    "NOT": "not",
    "IN": "in",
    "AS": "as",
    "DEF": "def",
    "FN": "fn",
    "CLASS": "class",
    "GLOBAL": "global",
    "IF": "if",
    "ELIF": "elif",
    "ELSE": "else",
    "WHILE": "while",
    "FOR": "for",
    "IMPORT": "import",
    "FROM": "from",
    "PASS": "pass",
    "RETURN": "return",
    "BREAK": "break",
    "CONTINUE": "continue",
    "TRUE": "True",
    "FALSE": "False",
    "NONE": "None",
    "NAME": "name",
    "NUMBER": "number",
    "STRING": "string",
    "_NEWLINE": "end of line",
    "_INDENT": "indent",
    "_DEDENT": "dedent",
}

# Internal tokens a user should never be told to expect.
_HIDDEN_TOKENS = {"_NEWLINE", "_INDENT", "_DEDENT", "WS_INLINE", "SH_COMMENT"}

_MAX_EXPECTED = 3


def _expected_display(expected):
    names = [
        _TOKEN_DISPLAY[name]
        for name in sorted(expected)
        if name in _TOKEN_DISPLAY and name not in _HIDDEN_TOKENS
    ]

    # A long or noisy expectation list helps nobody; omit it entirely.
    if not names or len(names) > _MAX_EXPECTED:
        return ""

    if len(names) == 1:
        listing = names[0]
    elif len(names) == 2:
        listing = f"{names[0]} or {names[1]}"
    else:
        listing = ", ".join(names[:-1]) + f" or {names[-1]}"

    return f", expected {listing}"


def to_syntax_error(error, source):
    token = getattr(error, "token", None)

    if token is not None:
        line = Line(
            source,
            token.line,
            token.column,
            token.end_column or token.column + 1,
        )

        if token.type == "$END":
            return NidavellirSyntaxError("Unexpected end of file", line=line)

        display = _TOKEN_DISPLAY.get(token.type)

        if display is None:
            return NidavellirSyntaxError("Syntax error", line=line)

        if display == "global":
            message = (
                "Global declarations must appear at the beginning of a function body."
            )
        else:
            message = f"Unexpected {display}"
            message += _expected_display(getattr(error, "expected", None) or ())

        return NidavellirSyntaxError(message, line=line)

    if hasattr(error, "char"):
        line = Line(
            source,
            error.line,
            error.column,
            error.column + 1,
        )

        return NidavellirSyntaxError(f"Unexpected character {error.char!r}", line=line)

    return NidavellirSyntaxError(f"Syntax error: {error}")
