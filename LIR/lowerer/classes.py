from language.magics import MagicKind
from language.types import ClassType, FunctionRefType, NoneType
from utils.errors import NidavellirInternalError

from HIR.irs import *

from ..lirs import *
from .lir_util import materialize


class Classes:
    def __init__(self, lowerer):
        self.lowerer = lowerer

        self.block_manager = lowerer.block_manager
        self.scope_manager = lowerer.scope_manager
        self.id_alloc = lowerer.id_alloc

    def _generate_field(self, field):
        assert isinstance(field, (DeclareIR, DeclareOnlyIR))
        value = field.value if isinstance(field, DeclareIR) else None
        if value is not None:
            default = self.lowerer.lower_expr(value)
        else:
            default = None

        return default

    def _generate_fields_table(self, fields):
        name_table = {}
        id_table = {}
        for field_id, field in enumerate(fields):
            default = self._generate_field(field)

            assert field.target.name not in name_table

            name_table[field.target.name] = field_id
            id_table[field_id] = (default, field.type)

        return name_table, id_table

    def visit_ClassIR(self, node):
        self._generate_class_composit(node)
        lowered = self._lower_methods(node)

        init_ir = node.magics.get(MagicKind.INITIALIZER)

        if init_ir is not None:
            self._synthesize_constructor(node, init_ir, lowered[id(init_ir)])
