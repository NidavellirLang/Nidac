from __future__ import annotations

from language.magics import MagicKind
from language.types import Type
from utils import SysArgs
import traceback

# from dataclasses import dataclass, fields, field as dc_field
from dataclasses import dataclass, fields as dc_fields, field as dc_field, is_dataclass
from AST.base import AST, IntrinsicAST
from typing import TYPE_CHECKING

from utils.traversal import Child
from utils.tree_utils import TreeReprMixin, _paint, _YELLOW

if TYPE_CHECKING:
    from .elaboration.symbol_tree.symbol_table import Scope


class TrackedList(list):
    def _log(self, operation, *args):
        print(
            f"\n[USES {operation}]"
            f"\n  OWNER: {getattr(self, 'owner', None)!r}"
            f"\n  ARGS: {args!r}",
            flush=True,
        )
        traceback.print_stack()

    def append(self, item):
        self._log("APPEND", item)
        super().append(item)

    def extend(self, items):
        items = list(items)
        self._log("EXTEND", items)
        super().extend(items)

    def insert(self, index, item):
        self._log("INSERT", index, item)
        super().insert(index, item)

    def __iadd__(self, items):
        self._log("IADD", items)
        return super().__iadd__(items)

    def __setitem__(self, key, value):
        self._log("SETITEM", key, value)
        super().__setitem__(key, value)


@dataclass(slots=True, repr=False, kw_only=True)
class Symbol(TreeReprMixin):
    _tree_skip_fields = ("ast_node",)

    type: Type | None = None
    ast_node: AST | None = None
    if SysArgs.log_uses_appends:
        uses: list["Symbol"] = dc_field(default_factory=TrackedList)
    else:
        uses: list["Symbol"] = dc_field(default_factory=list)

    def __setattr__(self, name, value):

        if name in SysArgs.log_set_sym_attr:
            try:
                old_value = object.__getattribute__(self, name)
            except AttributeError:
                old_value = "<UNSET>"

            print(
                f"\n[SYM ATTR WRITE] {type(self).__name__}.{name}"
                f"\n  SYMBOL: {getattr(self, 'name', '<UNSET>')}"
                f"\n  OLD: {old_value!r}"
                f"\n  NEW: {value!r}",
                flush=True,
            )

            traceback.print_stack()

        object.__setattr__(self, name, value)

    _VALUE_MAX_LEN = 100

    @classmethod
    def _tree_format_value(cls, value):
        if isinstance(value, Symbol):
            return cls._symbol_ref(value)

        if isinstance(value, (list, tuple)):
            # never ``repr`` the container: element ``__repr__`` expands to a
            # full tree under ``verbose_logs``, breaking single-line rendering.
            inner = ", ".join(cls._tree_format_value(item) for item in value)
            return _paint(f"[{inner}]", _YELLOW)

        result = TreeReprMixin._tree_format_value(value)

        limit = cls._VALUE_MAX_LEN
        if len(result) > limit:
            result = result[: limit - 3] + "..."

        return result

    @classmethod
    def _tree_render_list(cls, items, prefix, ref=False):
        lines = []

        for index, item in enumerate(items):
            last = index == len(items) - 1
            connector = "\u2514\u2500\u2500 " if last else "\u251c\u2500\u2500 "

            if ref or not cls._tree_is_node(item):
                lines.append(
                    f"{cls._tree_guides(prefix, connector)}"
                    f"{cls._tree_format_value(item)}"
                )
                continue

            lines.extend(cls._tree_render_node(item, prefix, connector))

        return lines

    @classmethod
    def _tree_ref_line(cls, name, value):
        if isinstance(value, (list, tuple)):
            return f"[{', '.join(cls._tree_format_value(item) for item in value)}]"

        return cls._tree_format_value(value)

    @staticmethod
    def _symbol_ref(value):
        cls = type(value).__name__

        name = getattr(value, "name", None)
        if name is None:
            name = getattr(value, "value", None)

        if isinstance(name, Symbol):
            # numeric/string symbols carry the value in ``value``
            inner = getattr(name, "value", None)
            name = inner if isinstance(inner, (str, int, float, bool)) else None
        elif name is not None and not isinstance(name, (str, int, float, bool)):
            name = None

        symbol_type = getattr(value, "type", None)

        parts = [cls]

        if name is not None:
            parts.append(repr(name))

        if symbol_type is not None:
            parts.append(f"type={type(symbol_type).__name__}")

        parts.append(f"@{id(value):x}")

        return f"<{' '.join(parts)}>"

    @property
    def node_id(self):
        ast_node = self.ast_node
        if ast_node:
            return ast_node.node_id


@dataclass(slots=True, repr=False, kw_only=True)
class AssignSymbol(Symbol):
    __children__ = ("target", Child("value", optional=True))

    target: VariableSymbol | FieldAccessSymbol
    value: Symbol | None

    declared: DeclareSymbol


@dataclass(slots=True, repr=False, kw_only=True)
class DeclareSymbol(Symbol):
    __children__ = ("target", Child("value", optional=True))

    target: IdentifierSymbol
    value: Symbol | None
    captured: bool = False


@dataclass(slots=True, repr=False, kw_only=True)
class GlobalAssignSymbol(Symbol):
    __children__ = ("target", "value")

    target: VariableSymbol
    value: Symbol

    declared: DeclareSymbol


@dataclass(slots=True, repr=False, kw_only=True)
class GlobalDeclareSymbol(Symbol):
    __children__ = ("target", Child("value", optional=True))

    target: IdentifierSymbol
    value: Symbol | None


@dataclass(slots=True, repr=False, kw_only=True)
class NumberSymbol(Symbol):
    value: int | float


@dataclass(slots=True, repr=False, kw_only=True)
class StringSymbol(Symbol):
    value: str


@dataclass(slots=True, repr=False, kw_only=True)
class NoneSymbol(Symbol):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class FunctionSymbol(Symbol):
    __children__ = ("args", "body")

    name: IdentifierSymbol
    args: list[Symbol] = dc_field(default_factory=list)
    body: list[Symbol] = dc_field(default_factory=list)
    returned: list[Symbol] = dc_field(default_factory=list)
    is_called: bool = False
    captures: list[int] = dc_field(default_factory=list)

    scope: Scope = None


@dataclass(slots=True, repr=False, kw_only=True)
class GlobalAccessSymbol(Symbol):
    names: list[str] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class ReturnSymbol(Symbol):
    __children__ = (Child("value", optional=True),)

    value: Symbol | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class CallSymbol(Symbol):
    __children__ = ("target", "arguments")
    _tree_skip_fields = ("ast_node", "lookup")

    target: IdentifierSymbol | FieldAccessSymbol

    arguments: list[Symbol] = dc_field(default_factory=list)
    lookup: Symbol | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class IntrinsicCallSymbol(Symbol):
    __children__ = ("target", "arguments")

    target: IdentifierSymbol
    arguments: list[Symbol] = dc_field(default_factory=list)
    intrinsic: IntrinsicAST | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class VariableSymbol(Symbol):
    _tree_skip_fields = ("ast_node", "lookup")

    name: str
    lookup: Symbol


@dataclass(slots=True, repr=False, kw_only=True)
class IntrinsicVarSymbol(Symbol):
    __tree_skip_fields__ = ("ast_node",)

    name: str
    Intrinsic: IntrinsicAST


@dataclass(slots=True, repr=False, kw_only=True)
class BinaryOpSymbol(Symbol):
    __children__ = ("left", "right")

    op: Symbol
    left: Symbol
    right: Symbol


@dataclass(slots=True, repr=False, kw_only=True)
class UnaryOpSymbol(Symbol):
    __children__ = ("right",)

    op: Symbol
    right: Symbol


@dataclass(slots=True, repr=False, kw_only=True)
class ForSymbol(Symbol):
    pass
    # TODO: impl
    # def __init__(self, target, source, body, loop_count, ast_node):
    #     self.target = target
    #     self.source = source
    #     self.ast_node = ast_node
    #     self.body = body
    #     self.loop_count = loop_count

    #     self.type = None


@dataclass(slots=True, repr=False, kw_only=True)
class UnavailableSymbol(Symbol):
    why: str


@dataclass(slots=True, repr=False, kw_only=True)
class ElifSymbol(Symbol):
    __children__ = ("cond", "body")

    cond: Symbol
    body: list[Symbol] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class ElseSymbol(Symbol):
    __children__ = ("body",)

    body: list[Symbol] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class IfSymbol(Symbol):
    __children__ = ("cond", "body", "elifs", Child("elses", optional=True), "merges")

    cond: Symbol
    body: list[Symbol]
    elifs: list[ElifSymbol] = dc_field(default_factory=list)
    elses: ElseSymbol = dc_field(default_factory=ElseSymbol)
    merges: list[MergeAssignmentSymbol] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class WhileSymbol(Symbol):
    __children__ = ("cond", "body")

    cond: Symbol
    body: list[Symbol] = dc_field(default_factory=list)


@dataclass(slots=True, repr=False, kw_only=True)
class BooleanSymbol(Symbol):
    value: bool


@dataclass(slots=True, repr=False, kw_only=True)
class ClassSymbol(Symbol):
    __children__ = ("name", "body")

    name: IdentifierSymbol
    body: list[Symbol] = dc_field(default_factory=list)

    fields: dict[str, Symbol] = dc_field(default_factory=dict)
    methods: dict[str, Symbol] = dc_field(default_factory=dict)
    magics: dict[MagicKind, FunctionSymbol] = dc_field(default_factory=dict)


@dataclass(slots=True, repr=False, kw_only=True)
class FieldAccessSymbol(Symbol):
    __children__ = ("target", Child("field", optional=True))

    target: FieldAccessSymbol | VariableSymbol
    access: IdentifierSymbol


@dataclass(slots=True, repr=False, kw_only=True)
class MergeAssignmentSymbol(Symbol):
    __children__ = ("merge_sym",)

    merge_sym: AssignSymbol
    debug_name: str


@dataclass(slots=True, repr=False, kw_only=True)
class IdentifierSymbol(Symbol):
    name: str
    lookup: Symbol | None = None
    resolve_name: str | None = None


@dataclass(slots=True, repr=False, kw_only=True)
class BreakSymbol(Symbol):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class ContinueSymbol(Symbol):
    pass


class PassSymbol(Symbol):
    pass


@dataclass(slots=True, repr=False, kw_only=True)
class IndexAccessSymbol(Symbol):
    target: VariableSymbol
    index: Symbol
