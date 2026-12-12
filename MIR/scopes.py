"""Scope-stacked bidirectional name <-> id mapping for MIR lowering.

Definitions land in the current scope; lookups walk outward through the
stack so inner scopes shadow outer ones. This is all the lowering walker
needs to resolve identifier names to their slot/temp ids while walking
structured scopes — no values, no types, just the mapping.
"""


class IdMap:
    """A stack of scopes, each mapping names to ids and ids back to names."""

    def __init__(self):
        self._scopes: list[dict[str, int]] = [{}]
        self._reverse: list[dict[int, str]] = [{}]

    def enter_scope(self):
        self._scopes.append({})
        self._reverse.append({})

    def exit_scope(self):
        if len(self._scopes) == 1:
            raise RuntimeError("Cannot exit global scope")

        self._scopes.pop()
        self._reverse.pop()

    def define(self, name, ident):
        """Bind ``name`` to ``ident`` in the current scope."""

        self._scopes[-1][name] = ident
        self._reverse[-1][ident] = name

        return ident

    def define_global(self, name, ident):
        """Bind ``name`` to ``ident`` in the outermost scope.

        For definitions made while an inner scope is active but owned by
        the module level — notably function names, whose handlers run
        inside their own function scope.
        """

        self._scopes[0][name] = ident
        self._reverse[0][ident] = name

        return ident

    def lookup(self, name):
        """Resolve ``name`` to its id, innermost scope first."""

        for scope in reversed(self._scopes):
            if name in scope:
                return scope[name]

        raise KeyError(name)

    def name_of(self, ident):
        """Resolve ``ident`` back to its name, innermost scope first."""

        for reverse in reversed(self._reverse):
            if ident in reverse:
                return reverse[ident]

        raise KeyError(ident)
