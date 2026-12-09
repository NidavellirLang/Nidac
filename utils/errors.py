import sys
from .sys_args_parser import SysArgs


# nidavellir error handler
def exception_handler(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, NidavellirError):
        print(exc_value)
    else:
        sys.__excepthook__(exc_type, exc_value, exc_traceback)


if not SysArgs.verbose_errors:
    sys.excepthook = exception_handler


class Line:
    def __init__(self, source, line, col_start, col_end):
        self.source = source
        self.line = line
        self.col_start = col_start
        self.col_end = col_end

    def __repr__(self):
        return f"Line({self.line}, {self.col_start}, {self.col_end})"


RED = "\033[31m"
BRIGHT_RED = "\033[91m"
CYAN = "\033[96m"
YELLOW = "\033[33m"
GRAY = "\033[90m"
BOLD = "\033[1m"
RESET = "\033[0m"

MAX_SNIPPET_LINES = 10


class NidavellirError(Exception):

    title = "Compile Error"

    def __init__(self, message, line=None, lines=None):
        self.message = message

        locations = list(lines) if lines else ([line] if line is not None else [])

        # Deduplicate by span, keeping the last occurrence: callers put the
        # main location last.
        seen = set()
        deduped = []

        for location in reversed(locations):
            span = (location.line, location.col_start, location.col_end)

            if span not in seen:
                seen.add(span)
                deduped.append(location)

        self.lines = list(reversed(deduped))
        super().__init__(message)

    @property
    def line(self):
        return self.lines[-1] if self.lines else None

    @property
    def related(self):
        return self.lines[:-1]

    def _render_snippet(self, locations):
        lines = locations[0].source.splitlines()
        main = locations[-1]

        targets = {}

        for location in locations:
            targets.setdefault(location.line, []).append(location)

        keep = set()

        for target in targets:
            for row in range(max(1, target - 3), min(len(lines), target + 3) + 1):
                keep.add(row)

        def runs():
            result = []

            for row in sorted(keep):
                if result and row == result[-1][1] + 1:
                    result[-1][1] = row
                else:
                    result.append([row, row])

            return result

        # Cap the rendered snippet: target rows always stay, context rows
        # farthest from any target are dropped first.
        while True:
            segments = runs()
            rendered = len(keep) + len(locations) + max(0, len(segments) - 1)

            if rendered <= MAX_SNIPPET_LINES:
                break

            droppable = keep - set(targets)

            if not droppable:
                break

            drop = max(
                droppable,
                key=lambda row: (min(abs(row - t) for t in targets), row),
            )
            keep.remove(drop)

        result = []

        for index, (start, end) in enumerate(segments):
            if index:
                result.append(f"{GRAY}   ...{RESET}")

            for i in range(start, end + 1):
                line_str = lines[i - 1].rstrip("\n")
                hits = targets.get(i, [])

                if any(hit is main for hit in hits):
                    result.append(f"{RED}{BOLD} {i:3d} |{RESET} {line_str}")
                elif hits:
                    result.append(f"{YELLOW} {i:3d} |{RESET} {line_str}")
                else:
                    result.append(f"{GRAY} {i:3d} |{RESET} {line_str}")

                for hit in hits:
                    caret_start = max(0, hit.col_start - 1)
                    caret_len = max(1, hit.col_end - hit.col_start)
                    color = (
                        f"{BRIGHT_RED}{BOLD}" if hit is main else f"{YELLOW}{BOLD}"
                    )

                    result.append(
                        f"{' ' * 7}{' ' * caret_start}"
                        f"{color}{'^' * caret_len}{RESET}"
                    )

        return result

    def __str__(self):

        if not self.lines:
            return f"{RED}{BOLD}{self.title}:{RESET} {self.message}"

        result = []

        line_numbers = sorted({location.line for location in self.lines})

        if len(line_numbers) == 1:
            label = f"Line {line_numbers[0]}"
        else:
            label = f"Lines {', '.join(map(str, line_numbers))}"

        result.append(
            f"\n{RED}{BOLD}{self.title}{RESET} {GRAY}({label}){RESET}"
        )
        result.extend(self._render_snippet(self.lines))

        result.append(f"\n{YELLOW}{self.message}{RESET}")

        return "\n".join(result)


class NidavellirSyntaxError(NidavellirError):
    title = "Syntax Error"


class NidavellirImportError(NidavellirError):
    pass


class NidavellirSemanticError(NidavellirError):
    pass


class NidavellirTypeError(NidavellirSemanticError):
    pass


class NidavellirNameError(NidavellirSemanticError):
    pass


class NidavellirMemoryError(NidavellirSemanticError):
    pass


class NidavellirCodegenError(NidavellirError):
    pass


class NidavellirInternalError(NidavellirError):
    pass


class NidavellirNotImplementedError(NidavellirError):
    pass


class NidavellirFileNotFoundError(NidavellirError):
    def __init__(self, message, file_path=None, line=None):
        self.file_path = file_path
        super().__init__(message, line)

    def __str__(self):
        parts = [
            f"{BRIGHT_RED}{BOLD}File not found{RESET}",
            f"  {self.message}",
        ]

        if self.file_path:
            location = f"  {GRAY}--> {RESET}{CYAN}{self.file_path}{RESET}"

            if self.line is not None:
                location += f"{GRAY}:{RESET}" f"{YELLOW}{self.line.line}{RESET}"

            parts.append(location)

        return "\n".join(parts)


class NidavellirGccError(NidavellirError):
    def __init__(self, message, stderr=None, returncode=None):
        self.stderr = stderr
        self.returncode = returncode
        super().__init__(message)

    def __str__(self):
        parts = [f"\n{RED}{BOLD}GCC Compilation Error{RESET}"]

        if self.returncode is not None:
            parts.append(f"{GRAY}Exit code: {self.returncode}{RESET}")

        if self.stderr:
            parts.append(self.stderr.rstrip())

        else:
            parts.append(f"{YELLOW}{self.message}{RESET}")

        return "\n".join(parts)
