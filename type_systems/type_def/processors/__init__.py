from .symbol_types import SymbolTypeProcessor
from .type_assignment import TypeAssignments


def get_type_processors():
    return (SymbolTypeProcessor, TypeAssignments)


__all__ = ["get_type_processors"]
