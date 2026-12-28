"""Generic pretty-printing for dataclass trees.

Any dataclass hierarchy can opt in by inheriting from :class:`TreeReprMixin`::

    @dataclass(slots=True, kw_only=True, repr=False)
    class Node(TreeReprMixin):
        name: str
        child: "Node" = None
        items: list["Node"] = dc_field(default_factory=list)

Scalar fields are inlined into the node label (``Node(name='x')``); nested
dataclasses and non-empty lists/tuples become branches. ``__repr__`` renders
the full tree only when ``SysArgs.verbose_logs`` is enabled, otherwise a
compact one-line label.

Hooks to override:

* ``_tree_is_node(value)`` - whether a value should be rendered as a subtree.
* ``_tree_format_value(value)`` - how scalar values are stringified/colored.
* ``_tree_skip_fields`` - field names that are never shown (e.g. ``node_id``).
"""

import sys

from dataclasses import fields as dc_fields, is_dataclass
from typing import Any, ClassVar

from .sys_args_parser import SysArgs

_RST = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_CYAN = "\033[36m"
_YELLOW = "\033[33m"
_GREEN = "\033[32m"
_MAGENTA = "\033[35m"
_BLUE = "\033[34m"


def _colors_enabled() -> bool:
    if SysArgs.disable_colors:
        return False
    return getattr(sys.stdout, "isatty", lambda: False)()


def _paint(text: str, *codes: str) -> str:
    if not _colors_enabled():
        return text

    return "".join(codes) + text + _RST


class TreeReprMixin:
    """Render a dataclass instance as an indented tree."""

    _tree_skip_fields: ClassVar[tuple[str, ...]] = ()

    #: Fields whose values are shared/cyclic references (``lookup``, ``uses``,
    #: ...). They are rendered as a single reference label and never descended
    #: into, which keeps the render terminating on cyclic graphs.
    _tree_ref_fields: ClassVar[tuple[str, ...]] = ("lookup", "uses")

    #: Ids of nodes on the current render path; siblings are still re-expanded.
    _tree_path: ClassVar[set[int]] = set()

    # ------------------------- overridable hooks -------------------------

    @classmethod
    def _tree_is_node(cls, value: Any) -> bool:
        """Whether ``value`` is a tree node (rendered as a subtree)."""
        return is_dataclass(value) and not isinstance(value, type)

    @classmethod
    def _tree_is_ref_field(cls, name: str) -> bool:
        """Whether a field is a reference (label only, no descent)."""
        return name in cls._tree_ref_fields

    @classmethod
    def _tree_ref_line(cls, name: str, value: Any) -> str:
        """Rendered line for a reference field."""
        return f"{_paint(name, _BLUE)}: {cls._tree_format_value(value)}"

    @classmethod
    def _tree_ref_entries(cls, items: list[Any]) -> list[Any]:
        """Reference fields whose list value should collapse to one entry."""
        return items

    @classmethod
    def _tree_format_value(cls, value: Any) -> str:
        """Stringify a scalar value, optionally colored."""
        if isinstance(value, str):
            return _paint(repr(value), _GREEN)

        if isinstance(value, (bool, int, float)):
            return _paint(repr(value), _MAGENTA)

        if isinstance(value, TreeReprMixin):
            # compact label; ``repr`` would expand to a full tree under -v
            return value._tree_label()

        return repr(value)

    # ------------------------------ internals ----------------------------

    def _tree_label(self) -> str:
        """``ClassName(field=value, ...)`` for scalar fields only."""
        parts = []

        for field in dc_fields(self):
            if field.name in self._tree_skip_fields or not field.repr:
                continue

            value = getattr(self, field.name)

            if value is None or self._tree_is_node(value):
                continue

            if isinstance(value, (list, tuple, dict)):
                if not value:
                    continue

                if self._tree_is_ref_field(field.name):
                    parts.append(
                        f"{_paint(field.name, _BLUE)}={self._tree_ref_line(field.name, value)}"
                    )

                continue

            parts.append(
                f"{_paint(field.name, _BLUE)}={self._tree_format_value(value)}"
            )

        name = _paint(type(self).__name__, _BOLD, _CYAN)
        return f"{name}({', '.join(parts)})" if parts else name

    @classmethod
    def _tree_child_fields(cls, node: "TreeReprMixin") -> list[tuple[str, Any]]:
        """Fields that need a branch: nested nodes and non-empty lists/tuples.

        Scalar fields are already inlined in ``_tree_label``, so they are
        skipped here to avoid showing the same value twice.
        """
        entries = []

        for field in dc_fields(node):
            if field.name in node._tree_skip_fields or not field.repr:
                continue

            value = getattr(node, field.name)

            if value is None:
                continue

            if isinstance(value, (list, tuple)):
                value = [item for item in value if item is not None]

                if not value:
                    continue

                entries.append((field.name, value))
            elif isinstance(value, dict):
                if not value:
                    continue

                entries.append((field.name, value))
            elif cls._tree_is_node(value):
                entries.append((field.name, value))

        return entries

    @classmethod
    def _tree_guides(cls, prefix: str, connector: str) -> str:
        return _paint(prefix + connector, _DIM)

    @classmethod
    def _tree_render_node(
        cls, node: "TreeReprMixin", prefix: str, connector: str
    ) -> list[str]:
        lines = [f"{cls._tree_guides(prefix, connector)}{node._tree_label()}"]
        child_prefix = prefix + ("    " if connector == "└── " else "│   ")

        node_id = id(node)
        if node_id in cls._tree_path:
            return lines

        cls._tree_path.add(node_id)

        try:
            lines.extend(cls._tree_render_fields(node, child_prefix))
        finally:
            cls._tree_path.discard(node_id)

        return lines

    @classmethod
    def _tree_render_list(
        cls, items: list[Any], prefix: str, ref: bool = False
    ) -> list[str]:
        lines = []

        if ref:
            for index, item in enumerate(cls._tree_ref_entries(list(items))):
                last = index == len(items) - 1
                connector = "└── " if last else "├── "
                lines.append(
                    f"{cls._tree_guides(prefix, connector)}"
                    f"{cls._tree_format_value(item)}"
                )

            return lines

        for index, item in enumerate(items):
            last = index == len(items) - 1
            connector = "└── " if last else "├── "

            if cls._tree_is_node(item):
                lines.extend(cls._tree_render_node(item, prefix, connector))
            else:
                lines.append(
                    f"{cls._tree_guides(prefix, connector)}"
                    f"{cls._tree_format_value(item)}"
                )

        return lines

    @classmethod
    def _tree_render_dict(cls, items: dict, prefix: str) -> list[str]:
        lines = []

        for index, (key, item) in enumerate(items.items()):
            last = index == len(items) - 1
            connector = "└── " if last else "├── "
            child_prefix = prefix + ("    " if last else "│   ")
            head = (
                f"{cls._tree_guides(prefix, connector)}" f"{_paint(str(key), _BLUE)}: "
            )

            if cls._tree_is_node(item):
                lines.append(head + item._tree_label())

                item_id = id(item)
                if item_id not in cls._tree_path:
                    cls._tree_path.add(item_id)

                    try:
                        lines.extend(cls._tree_render_fields(item, child_prefix))
                    finally:
                        cls._tree_path.discard(item_id)
            else:
                lines.append(head + cls._tree_format_value(item))

        return lines

    @classmethod
    def _tree_render_fields(cls, node: "TreeReprMixin", prefix: str) -> list[str]:
        entries = cls._tree_child_fields(node)
        lines = []

        for index, (name, value) in enumerate(entries):
            last = index == len(entries) - 1
            connector = "└── " if last else "├── "
            child_prefix = prefix + ("    " if last else "│   ")
            is_ref = cls._tree_is_ref_field(name)

            if isinstance(value, dict):
                lines.append(
                    f"{cls._tree_guides(prefix, connector)}{_paint(name, _BLUE)}"
                )

                if is_ref and value:
                    lines[-1] += f": {cls._tree_ref_line(name, value)}"
                    continue

                lines.extend(cls._tree_render_dict(value, child_prefix))
            elif isinstance(value, (list, tuple)):
                lines.append(
                    f"{cls._tree_guides(prefix, connector)}{_paint(name, _BLUE)}"
                )

                if is_ref and value:
                    lines[-1] += f": {cls._tree_ref_line(name, value)}"
                    continue

                lines.extend(
                    cls._tree_render_list(list(value), child_prefix, ref=is_ref)
                )
            elif is_ref:
                lines.append(
                    f"{cls._tree_guides(prefix, connector)}"
                    f"{cls._tree_ref_line(name, value)}"
                )
            else:
                lines.append(
                    f"{cls._tree_guides(prefix, connector)}"
                    f"{_paint(name, _BLUE)}: {value._tree_label()}"
                )

                value_id = id(value)
                if value_id not in cls._tree_path:
                    cls._tree_path.add(value_id)

                    try:
                        lines.extend(cls._tree_render_fields(value, child_prefix))
                    finally:
                        cls._tree_path.discard(value_id)

        return lines

    # ------------------------------- public ------------------------------

    def tree_repr(self) -> str:
        lines = [self._tree_label()]

        node_id = id(self)
        # Guard the root like any other descent entry; ``added`` keeps a
        # reentrant ``tree_repr`` (e.g. via ``repr`` during formatting) from
        # discarding an ancestor's entry.
        added = node_id not in self._tree_path
        if added:
            self._tree_path.add(node_id)

        try:
            lines.extend(self._tree_render_fields(self, ""))
        finally:
            if added:
                self._tree_path.discard(node_id)

        return "\n".join(lines)

    def __repr__(self):
        if SysArgs.verbose_logs:
            return self.tree_repr()

        return self._tree_label()
