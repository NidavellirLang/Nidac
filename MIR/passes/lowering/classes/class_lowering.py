from ....mirs import *
from language.magics import MagicKind
from language.types import *
from utils.rewriter import Rewriter, ReplaceMany
from utils import VisitDispatcher

from .type_converts import class_type_to_dataslot_type


class ClassLoweringPass(VisitDispatcher, Rewriter):
    targets = (ClassMIR, CallMIR)

    def __init__(self):
        self.dataslots = {}
        self.initializers = {}

    def id_alloc(self):
        return self.ctx["id_alloc"].alloc()

    # --------------------------
    # -------- Helpers ---------
    # --------------------------

    def _get_class_type(self, class_id):
        symbol = self.ctx["symbol_table"].lookup_symbol_id(class_id)
        return ClassType(ref=symbol.type)

    def _load(self, ident, type):
        return VariableMIR(target=ident, type=type)

    def _dataslot(self, id, declarations, initializer):
        dataslot = DataslotMIR(
            id=id,
            declarations=declarations,
            initializer=initializer,
        )
        assert id not in self.dataslots
        self.dataslots[id] = dataslot

        return dataslot

    # --------------------------
    # --------- Fields ---------
    # --------------------------

    def _create_fields(self, fields):
        result = []

        for field in fields:
            if isinstance(field, DeclareMIR):
                result.append((field.target, field.value, field.type))
            elif isinstance(field, DeclareOnlyMIR):
                result.append((field.target, None, field.type))
            else:
                raise TypeError(f"Unexpected field node: {type(field).__name__}")

        return result

    def _create_dataslot_fields(self, fields):
        return [DeclareOnlyMIR(target=ident, type=type) for ident, _, type in fields]

    def _create_field_setters(self, fields, instance_id, class_type):
        setters = []
        instance_variable = VariableMIR(
            target=instance_id,
            type=class_type,
        )

        for ident, default, type in fields:
            if default is None:
                continue

            access = FieldAccessMIR(
                target=instance_variable,
                access=ident,
                type=type,
            )

            setters.append(
                FieldAssignMIR(
                    target=access,
                    value=default,
                )
            )

        return setters

    # --------------------------
    # ------- Dataslot ---------
    # --------------------------

    def _create_dataslot_initializer(self, fields, class_type):
        param = ParamMIR(id=self.id_alloc(), type=class_type)

        setters = self._create_field_setters(fields, param.id, class_type)

        return FunctionMIR(
            id=self.id_alloc(),
            args=[param],
            body=[
                *setters,
                ReturnMIR(value=ConstantMIR(value=None, type=NoneType())),
            ],
            type=NoneType(),
        )

    def _create_dataslot(self, node):
        fields = self._create_fields(node.fields)
        class_type = self._get_class_type(node.id)

        initializer = self._create_dataslot_initializer(
            fields,
            class_type,
        )

        dataslot_id = self.id_alloc()
        dataslot = self._dataslot(
            id=node.id,
            declarations=self._create_dataslot_fields(fields),
            initializer=initializer.id,
        )

        # Store the dataslot type in a dedicated dict for later stages
        # (type inference, etc.). mir_index holds ClassMIR nodes,
        # so it cannot be used for this.
        dataslot_types = self.ctx.setdefault("dataslot_types", {})
        dataslot_types[node.id] = class_type_to_dataslot_type(class_type, dataslot_id)

        return dataslot, initializer

    # --------------------------
    # ------ Initializer -------
    # --------------------------

    def _call_initializer(self, initializer, instance_id, instance_type):
        return StmtExprMIR(
            expr=CallMIR(
                callee=self._load(initializer.id, initializer.type),
                args=[self._load(instance_id, instance_type)],
            )
        )

    def _call_post_initializer(self, post_init, instance_id, instance_type, params):
        return StmtExprMIR(
            expr=CallMIR(
                callee=self._load(post_init.id, post_init.type),
                args=[
                    self._load(instance_id, instance_type),
                    *[self._load(param.id, param.type) for param in params],
                ],
            )
        )

    def _create_first_initializer(self, node, dataslot_initializer):
        post_init = node.magics.get(MagicKind.INITIALIZER)

        class_type = self._get_class_type(node.id)
        instance_id = self.id_alloc()

        body = [
            DeclareMIR(
                target=instance_id,
                value=DataslotCreateMIR(
                    target=node.id,
                    type=class_type,
                ),
                type=class_type,
            ),
            self._call_initializer(
                dataslot_initializer,
                instance_id,
                class_type,
            ),
        ]

        params = post_init.args[1:] if post_init is not None else []

        if post_init is not None:
            body.append(
                self._call_post_initializer(
                    post_init,
                    instance_id,
                    class_type,
                    params,
                )
            )

        body.append(ReturnMIR(value=self._load(instance_id, class_type)))

        return FunctionMIR(
            id=self.id_alloc(),
            args=params,
            body=body,
            type=class_type,
        )

    # --------------------------
    # -------- Methods ---------
    # --------------------------

    def _create_methods(self, methods, magics):
        return [*methods, *magics.values()]

    # --------------------------
    # -------- Visitor ---------
    # --------------------------

    def visit_ClassMIR(self, node):
        dataslot, dataslot_initializer = self._create_dataslot(node)

        initializer = self._create_first_initializer(
            node,
            dataslot_initializer,
        )

        self.initializers[dataslot_initializer.id] = dataslot_initializer
        self.initializers[node.id] = initializer

        methods = self._create_methods(node.methods, node.magics)

        return ReplaceMany(
            [
                dataslot,
                dataslot_initializer,
                initializer,
                *methods,
            ]
        )

    def visit_CallMIR(self, node):
        callee_type = node.callee.type
        if not isinstance(callee_type, ClassRefType):
            return node

        class_id = callee_type.class_id
        dataslot = self.dataslots.get(class_id)
        assert dataslot is not None

        assert isinstance(dataslot, DataslotMIR)

        initializer = self.initializers.get(class_id)
        assert isinstance(initializer, FunctionMIR)

        node.callee = self._load(
            initializer.id,
            initializer.type,
        )

        return node
