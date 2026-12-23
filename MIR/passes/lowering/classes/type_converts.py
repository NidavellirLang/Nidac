from ....mirs import *
from utils.rewriter import Rewriter
from utils import VisitDispatcher
from language.types import ClassType, ClassRefType, DataslotType, DataslotRefType

_TYPE_FIELD_NODES = (
    VariableMIR,
    ConstantMIR,
    FieldAccessMIR,
    BoundMethodMIR,
    DataslotCreateMIR,
    FunctionMIR,
    DeclareMIR,
    DeclareOnlyMIR,
    GlobalDeclareMIR,
    ParamMIR,
)


def class_type_to_dataslot_type(
    class_type: ClassType, dataslot_id: int
) -> DataslotType:
    ref = DataslotRefType(dataslot_id=dataslot_id, args_type=class_type.ref.args_type)
    return DataslotType(ref=ref)


def class_ref_to_dataslot_ref(
    class_ref: ClassRefType, dataslot_id: int
) -> DataslotRefType:
    return DataslotRefType(dataslot_id=dataslot_id, args_type=class_ref.args_type)


class TypeConvertPass(Rewriter):
    targets = _TYPE_FIELD_NODES
    order = "post"

    def visit(self, node):
        if type(node) not in _TYPE_FIELD_NODES:
            return node

        ds_types = self.ctx.get("dataslot_types", {})
        t = node.type

        if isinstance(t, ClassType):
            ds = ds_types.get(t.ref.class_id)
            if ds is not None:
                node.type = ds
        elif isinstance(t, ClassRefType):
            ds = ds_types.get(t.class_id)
            if ds is not None:
                node.type = ds.ref

        return node
