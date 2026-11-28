"""Type system package.

``TypeSystem`` is imported lazily: ``semantic.symbol_types`` imports
``type_systems.types``, so eagerly pulling ``main`` here would close a cycle.
"""

__all__ = ["TypeSystem"]


def __getattr__(name):
    if name == "TypeSystem":
        from .main import TypeSystem

        return TypeSystem

    raise AttributeError(name)
