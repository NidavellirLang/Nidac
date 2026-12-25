from dataclasses import fields as dataclass_fields

from utils import VisitDispatcher, iter_children
from language.types import *


class TypeConverter(VisitDispatcher):
    """Bottom-up type conversion, one instance per owner.

    Instances carry per-conversion state (the ``id`` memo below), so
    callers instantiate their own converter instead of sharing a global:
    ``TypeConverter()(typ)`` or, for anything converting repeatedly,
    store one instance and call it.
    """

    __allow_generic__ = True

    def __init__(self):
        # Per-conversion memo, keyed by ``id(typ)``. A type whose
        # conversion creates a new object gets its placeholder registered
        # before its children are converted, so a back-edge to a type
        # still being converted (a class reaching itself through
        # ``ref``/``args_type``) already points at the object that will
        # be filled in when the conversion finishes -- nothing is left
        # unconverted. Cleared when the outermost conversion returns.
        self._converted = {}
        self._depth = 0

    def generic_visit(self, typ):
        return typ

    def visit_ClassRefType(self, typ: ClassRefType):
        return DataslotRefType(args_type=typ.args_type, dataslot_id=typ.class_id)

    def visit_ClassType(self, typ: ClassType):
        assert typ.ref is not None

        ref = self.visit(typ.ref)

        # ``fields``/``methods``/``magics`` are not carried over: later
        # stages never read them off the converted type (the canonical
        # DataslotType is rebuilt with empty tables by
        # ClassLoweringPass; member info comes from ClassMIR nodes / the
        # symbol table, and these keys are still names, not field ids).
        # After solver.finalize the tables are empty anyway.
        return DataslotType(ref=ref)

    def _placeholder(self, typ):
        """The empty converted object for ``typ``, or ``None`` when the
        conversion keeps ``typ`` itself (everything ``generic_visit``
        handles).
        """

        if isinstance(typ, ClassRefType):
            return DataslotRefType(dataslot_id=typ.class_id, args_type=[])

        if isinstance(typ, ClassType):
            ref = typ.ref
            dataslot_id = getattr(ref, "class_id", getattr(ref, "dataslot_id", None))
            assert dataslot_id is not None

            return DataslotType(
                ref=DataslotRefType(dataslot_id=dataslot_id, args_type=[]),
                fields={},
                methods={},
            )

        return None

    def iter_childrens(self, typ):
        """Yield ``(field_name, converted_child)`` for ``typ``'s children.

        Children are converted through ``__call__`` first, so by the time
        the handler for ``typ`` itself runs, every child it reads off the
        node is already converted.
        """

        for name, child in iter_children(typ):
            if isinstance(child, list):
                yield name, [self(item) for item in child]
            elif isinstance(child, dict):
                yield name, {key: self(item) for key, item in child.items()}
            else:
                yield name, self(child)

    def __call__(self, typ):
        if self._depth == 0:
            self._converted = {}

        converted = self._converted.get(id(typ))

        if converted is not None:
            return converted

        placeholder = self._placeholder(typ)
        self._converted[id(typ)] = placeholder if placeholder is not None else typ

        self._depth += 1

        try:
            for name, child in self.iter_childrens(typ):
                setattr(typ, name, child)

            result = self.visit(typ)
        finally:
            self._depth -= 1

            if self._depth == 0:
                self._converted = {}

        if placeholder is None:
            return result

        # Fill the placeholder every back-edge already points at with
        # whatever the handler produced.
        for field in dataclass_fields(result):
            setattr(placeholder, field.name, getattr(result, field.name))

        return placeholder
