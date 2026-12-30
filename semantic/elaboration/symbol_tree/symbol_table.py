from ...symbol_types import *
from AST.base import *
from utils.errors import *
from utils.hashability import ishashable
from .scope_types import ScopeType


class SymbolRegistry:
    __slots__ = (
        "norm_assignments",
        "norm_functions",
        "norm_classes",
        "symbols_by_id",
    )

    def __init__(self):
        self.norm_assignments = {}
        self.norm_functions = {}
        self.norm_classes = {}
        self.symbols_by_id = {}

    def _define(self, table, name, symbol, category):
        if name in table and not isinstance(table[name], UnavailableSymbol):
            current = table[name]
            raise NidavellirSemanticError(
                f"{category} '{name}' already exists in scope "
                "and cannot be redefined",
                lines=[current.ast_node.line, symbol.ast_node.line],
            )

        table[name] = symbol
        return symbol

    # Analyzer API: normal names.

    def define_assignment(self, name, symbol):
        self._define(self.norm_assignments, name, symbol, "Assignment")

    def define_func(self, name, symbol):
        return self._define(self.norm_functions, name, symbol, "Function")

    def define_class(self, name, symbol):
        return self._define(self.norm_classes, name, symbol, "Class")

    # Global symbol registry: all symbol categories share one ID namespace.

    def define_symbol_id(self, symbol_id, symbol):
        existing = self.symbols_by_id.get(symbol_id)

        if existing is not None:
            if symbol is None:
                raise Exception()
            if existing.ast_node is symbol.ast_node:
                self.symbols_by_id[symbol_id] = symbol
                return symbol

            raise NidavellirInternalError(
                f"Duplicate symbol ID '{symbol_id}'",
                symbol.ast_node.line,
            )

        self.symbols_by_id[symbol_id] = symbol
        return symbol

    def lookup_symbol_id(self, symbol_id):
        return self.symbols_by_id.get(symbol_id)


class Scope:
    __slots__ = ("parent", "registry", "scope_type", "declared_globals", "captured")

    def __init__(self, parent=None, *, scope_type):
        if parent is None and scope_type is not ScopeType.GLOBAL:
            raise NidavellirInternalError("root scope must be GLOBAL")

        if parent is not None and scope_type is ScopeType.GLOBAL:
            raise NidavellirInternalError("only the root scope can be GLOBAL")

        self.parent = parent
        self.registry = SymbolRegistry()
        self.scope_type = scope_type

        self.declared_globals = set()
        self.captured = set()

    # Analyzer lookups: normal names.

    def _lookup_name(self, name, category, outer=True):
        scope = self
        while scope is not None:
            if not ishashable(name):
                return None

            # Bodies register into the IF scope; elif/else scopes are
            # its children, so lookups from them must skip it or they
            # would see sibling-branch declarations.
            if scope is not self and scope.scope_type is ScopeType.IF:
                scope = scope.parent
                continue

            symbol = getattr(scope.registry, category).get(name)
            if symbol is not None:
                return symbol

            # I do this here to prevent functions from accessing objects
            # they do not declare global access to.
            if not outer and scope.scope_type is ScopeType.FUNCTION:
                return None

            scope = scope.parent

        return None

    def lookup_assignment_name(self, name):
        """Blind assignment lookup: find the definition, no read/write policy."""

        return self._lookup_name(name, "norm_assignments", outer=True)

    def lookup_assignment_name_global(self, name):

        return self._lookup_name(name, "norm_assignments", outer=True)

    def lookup_read_name(self, name, outer=False):
        return self._lookup_name(name, "norm_assignments", outer=outer)

    def lookup_write_name(self, name, outer=False):
        return self._lookup_name(name, "norm_assignments", outer=outer)

    def lookup_func_name(self, name):
        return self._lookup_name(name, "norm_functions")

    def lookup_class_name(self, name):
        return self._lookup_name(name, "norm_classes")

    # Definitions: current scope only.

    def define_assignment(self, name, symbol):
        return self.registry.define_assignment(name, symbol)

    def define_func(self, name, symbol):
        return self.registry.define_func(name, symbol)

    def define_class(self, name, symbol):
        return self.registry.define_class(name, symbol)

    # Global symbol ID registration.

    def define_symbol_id(self, symbol_id, symbol):
        return self.registry.define_symbol_id(symbol_id, symbol)

    def lookup_symbol_id(self, symbol_id):
        return self.registry.lookup_symbol_id(symbol_id)

    def declare_global(self, name):
        self.declared_globals.add(name)

    def capture(self, name):
        self.captured.add(name)

    def is_captured(self, name):
        return name in self.captured

    def declares_global(self, name):
        return name in self.declared_globals


class SymbolTableManager:
    __slots__ = ("global_scope", "current_scope", "prescopes")

    def __init__(self):
        self.global_scope = Scope(scope_type=ScopeType.GLOBAL)
        self.current_scope = self.global_scope
        # Scopes opened by a pre-pass (e.g. function registration), keyed by
        # node_id so the real traversal can re-enter the very same scope.
        self.prescopes = {}

    def enter_scope(self, scope_type, node_id=None):
        if node_id is not None and node_id in self.prescopes:
            scope = self.prescopes.pop(node_id)
            scope.parent = self.current_scope
            self.current_scope = scope
            return scope

        scope = Scope(
            parent=self.current_scope,
            scope_type=scope_type,
        )
        self.current_scope = scope
        return scope

    def exit_scope(self):
        parent = self.current_scope.parent

        if parent is None:
            raise NidavellirInternalError("Cannot exit global scope")

        self.current_scope = parent

    # Analyzer API: normal-name lookups.

    def lookup_assignment_name(self, name):
        return self.current_scope.lookup_assignment_name(name)

    def lookup_assignment_name_global(self, name):
        return self.global_scope.lookup_assignment_name_global(name)

    def lookup_read_name(self, name, outer=True):
        return self.current_scope.lookup_read_name(name, outer=outer)

    def lookup_write_name(self, name, outer=False):
        return self.current_scope.lookup_write_name(name, outer=outer)

    def lookup_func_name(self, name):
        return self.current_scope.lookup_func_name(name)

    def lookup_class_name(self, name):
        return self.current_scope.lookup_class_name(name)

    # Definitions register the name in the current scope and the ID globally.

    def define_assignment_name(self, name, symbol):
        self.current_scope.define_assignment(name, symbol)
        return symbol

    def define_assignment_id(self, symbol_id, symbol):
        self.global_scope.define_symbol_id(symbol_id, symbol)
        return symbol

    def define_assignment(self, name, symbol_id, symbol):
        self.current_scope.define_assignment(name, symbol)
        self.global_scope.define_symbol_id(symbol_id, symbol)
        return symbol

    def define_func(self, name, symbol_id, symbol):
        self.current_scope.define_func(name, symbol)
        self.global_scope.define_symbol_id(symbol_id, symbol)
        return symbol

    def define_func_name(self, name, symbol):
        # A function name is visible at most one scope up from where
        # it is defined — the enclosing scope, falling back to global.
        parent = self.current_scope.parent or self.global_scope
        parent.define_func(name, symbol)

    def define_class(self, name, symbol_id, symbol):
        self.current_scope.define_class(name, symbol)
        self.global_scope.define_symbol_id(symbol_id, symbol)
        return symbol

    def define_class_in_parent(self, name, symbol_id, symbol):
        parent = self.current_scope.parent or self.global_scope
        parent.define_class(name, symbol)
        self.global_scope.define_symbol_id(symbol_id, symbol)
        return symbol

    # Public ID lookups: one global namespace.

    def lookup_symbol_id(self, symbol_id):
        return self.global_scope.lookup_symbol_id(symbol_id)

    def define_symbol_id(self, symbol_id, symbol):
        return self.global_scope.define_symbol_id(symbol_id, symbol)

    def add_global_effect(self, name):
        # Kept for compatibility: records a declared global in the
        # current scope and the module scope.
        if self.current_scope is self.global_scope:
            raise NidavellirInternalError("add_global_effect called in global scope")

        self.current_scope.declare_global(name)
        self.global_scope.declare_global(name)

    def declare_global(self, name):
        if self.current_scope is self.global_scope:
            raise NidavellirInternalError("declare_global called in global scope")

        self.current_scope.declare_global(name)

    def capture(self, name):
        self.current_scope.capture(name)

    def declares_global(self, name):
        return self.current_scope.declares_global(name)

    def is_captured(self, name):
        return self.current_scope.is_captured(name)

    def has_global_reference(self, name):
        return self.current_scope.declares_global(name)

    def has_global_access(self, name):
        return name in self.global_scope.declared_globals

    def has_global_scope(self):
        return self.current_scope is self.global_scope

    # Compatibility helpers; remove these once all callers use lookup_symbol_id.

    def lookup_assignment_name_id(self, symbol_id):
        symbol = self.lookup_symbol_id(symbol_id)
        return symbol if isinstance(symbol, AssignSymbol) else None

    def lookup_func_id(self, symbol_id):
        symbol = self.lookup_symbol_id(symbol_id)
        return symbol if isinstance(symbol, FunctionSymbol) else None

    def lookup_class_id(self, symbol_id):
        symbol = self.lookup_symbol_id(symbol_id)
        return symbol if isinstance(symbol, ClassSymbol) else None
