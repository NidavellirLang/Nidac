from __future__ import annotations

from dataclasses import dataclass, field as dc_field

from language.types import Type

from utils.traversal import Child

from .base import MIRNode
from .values import Argument


@dataclass(slots=True, repr=False, kw_only=True)
class Module(MIRNode):
    __children__ = (
        # "globals",
        "functions",
        Child("initializer", optional=True),
    )

    # TODO: impl
    # globals: list[Global] = dc_field(default_factory=list)

    functions: list[Function] = dc_field(default_factory=list)

    initializer: Function | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class Function(MIRNode):
    __children__ = ("args", "body")

    id: int
    args: list[Argument] = dc_field(default_factory=list)
    body: list[MIRNode] = dc_field(default_factory=list)
    type: Type | None = None
