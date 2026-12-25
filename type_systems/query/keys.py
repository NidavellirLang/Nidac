from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from enum import Enum
from typing import Optional
from language.types import Type
from utils.errors import Line, NidavellirError
from utils.tree_utils import TreeReprMixin


class QueryKind(Enum):
    TYPE_OF_EXPRESSION = "type_of_expression"
    TYPE_OF_SYMBOL = "type_of_symbol"
    FUNCTION_SIGNATURE = "function_signature"
    TYPE_OF_CALL = "type_of_call"


@dataclass(frozen=True, slots=True)
class QueryKey:
    kind: QueryKind
    target_id: int


@dataclass(slots=True, kw_only=True)
class QueryResult:
    type: Optional[Type] = None
    error: Optional[NidavellirError] = None

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass(eq=False, slots=True)
class TypeVar(TreeReprMixin):
    name: str
    id: int
    binding: Type | TypeVar | None = None
    line: Line | None = None


@dataclass(eq=False, slots=True)
class FunctionRefTypeVar(TypeVar):
    args_type: list[Type | TypeVar] = dc_field(default_factory=list)
    return_type: Type | TypeVar | None = None
