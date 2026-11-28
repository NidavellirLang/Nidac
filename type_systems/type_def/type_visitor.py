"""Traversal binding for the automatic type definition engine.

The engine walks the symbol tree, so the traversal is configured to hand every
symbol to the processors exactly once: the symbol graph is cyclic (a symbol
points at the symbols it uses, which point back) and each symbol must be typed
at most once.
"""

from utils.traversal import Parent, Traversal

from .pipeline import DEFAULT_PROCESSORS


class TypeTraversal(Traversal):
    PROCESSORS = DEFAULT_PROCESSORS
    VISIT_ONCE = True


__all__ = ["Parent", "TypeTraversal"]
