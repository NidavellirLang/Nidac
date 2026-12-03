from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Callable


class QueryState(Enum):
    COMPUTING = auto()
    RESOLVED = auto()
    FAILED = auto()


@dataclass(slots=True)
class QueryEntry:
    state: QueryState
    result: Any = None
    error: Exception | None = None
