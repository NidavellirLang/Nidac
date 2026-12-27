from ....mirs import *
from language.magics import MagicKind
from language.types import *
from utils.rewriter import Rewriter, ReplaceMany, Lift
from utils import VisitDispatcher


class ClassLoweringPass(VisitDispatcher, Rewriter):
    targets = (ClassMIR, CallMIR)
    statement_types = (StmtMIR,)

    def __init__(self):
        self.dataslots = {}
        self.initializers = {}

    def id_alloc(self):
        return self.ctx["id_alloc"].alloc()

    # --------------------------
    # -------- Helpers ---------
    # --------------------------

    def _load(self, ident, type):
        return self._create_mir(VariableMIR, target=ident, type=type)

    def _create_mir(self, mir, **kw):
        node = mir(**kw)

        if isinstance(node, (FunctionMIR, ParamMIR, DataslotMIR)):
            key = node.id
        elif isinstance(node, (DeclareMIR, DeclareOnlyMIR)):
            key = node.target
        else:
            key = None

        if key is not None:
            self.ctx["mir_index"][key] = node

        return node

    def _dataslot(self, id, declarations, initializer, typ):
        dataslot = self._create_mir(
            DataslotMIR,
            id=id,
            declarations=declarations,
            initializer=initializer,
            type=typ,
        )

        assert id not in self.dataslots
        self.dataslots[id] = dataslot

        return dataslot

    def _function(self, id, args, body, return_type):
        typ = FunctionRefType(
            function_id=id,
            args_type=[arg.type for arg in args],
            return_type=return_type,
        )

        return self._create_mir(FunctionMIR, id=id, args=args, body=body, type=typ)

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
        return [
            self._create_mir(DeclareOnlyMIR, target=ident, type=type)
            for ident, _, type in fields
        ]

    def _create_field_setters(self, fields, instance_id, class_type):
        setters = []
        instance_variable = self._create_mir(
            VariableMIR,
            target=instance_id,
            type=class_type,
        )

        for ident, default, type in fields:
            if default is None:
                continue

            access = self._create_mir(
                FieldAccessMIR,
                target=instance_variable,
                access=ident,
                type=type,
            )

            setters.append(
                self._create_mir(
                    FieldAssignMIR,
                    target=access,
                    value=default,
                )
            )

        return setters

    # --------------------------
    # ------- Dataslot ---------
    # --------------------------

    def _create_dataslot_initializer(self, fields, dataslot_type):
        param = self._create_mir(ParamMIR, id=self.id_alloc(), type=dataslot_type)

        setters = self._create_field_setters(fields, param.id, dataslot_type)
        func_id = self.id_alloc()
        return self._function(
            id=func_id,
            args=[param],
            body=[
                *setters,
                self._create_mir(
                    ReturnMIR,
                    value=self._create_mir(
                        ConstantMIR,
                        value=None,
                        type=NoneType(),
                    ),
                ),
            ],
            return_type=NoneType(),
        )

    def _create_dataslot(self, node):
        fields = self._create_fields(node.fields)
        dataslot_type = node.type

        initializer = self._create_dataslot_initializer(
            fields,
            dataslot_type,
        )

        dataslot = self._dataslot(
            id=node.id,
            declarations=self._create_dataslot_fields(fields),
            initializer=initializer.id,
            typ=node.type,
        )

        return dataslot, initializer

    # --------------------------
    # ------ Initializer -------
    # --------------------------

    def _call_initializer(self, initializer, instance_id, instance_type):
        return StmtExprMIR(
            expr=self._create_mir(
                CallMIR,
                callee=self._load(initializer.id, initializer.type),
                args=[self._load(instance_id, instance_type)],
            )
        )

    def _call_post_initializer(self, post_init, instance_id, instance_type, params):
        return StmtExprMIR(
            expr=self._create_mir(
                CallMIR,
                callee=self._load(post_init.id, post_init.type),
                args=[
                    self._load(instance_id, instance_type),
                    *[self._load(param.id, param.type) for param in params],
                ],
            )
        )

    def _create_first_initializer(
        self, node, dataslot_initializer, allow_custom_alloc=True
    ):
        post_init = node.magics.get(MagicKind.INITIALIZER)

        dataslot_type = node.type
        instance_id = self.id_alloc()

        if allow_custom_alloc:
            body = []
        else:
            body = [
                self._create_mir(
                    DeclareMIR,
                    target=instance_id,
                    value=self._create_mir(
                        DataslotCreateMIR,
                        target=node.id,
                        type=dataslot_type,
                    ),
                    type=dataslot_type,
                ),
            ]

        body.append(
            self._call_initializer(
                dataslot_initializer,
                instance_id,
                dataslot_type,
            )
        )

        params = post_init.args[1:] if post_init is not None else []
        if allow_custom_alloc:
            params.insert(
                0,
                self._create_mir(
                    ParamMIR,
                    id=instance_id,
                    type=dataslot_type,
                ),
            )

        if post_init is not None:
            body.append(
                self._call_post_initializer(
                    post_init,
                    instance_id,
                    dataslot_type,
                    params,
                )
            )

        body.append(
            self._create_mir(ReturnMIR, value=self._load(instance_id, dataslot_type))
        )

        return self._function(
            id=self.id_alloc(),
            args=params,
            body=body,
            return_type=dataslot_type,
        )

    def _call_first_initializer(self, node, instance_id, instance_type):
        return StmtExprMIR(
            expr=self._create_mir(
                CallMIR,
                callee=self._load(node.id, node.type),
                args=[self._load(instance_id, instance_type)],
            )
        )

    def _create_custom_alloc_dataslot(self, call, initializer):
        create = self._create_mir(
            DeclareMIR,
            target=self.id_alloc(),
            value=self._create_mir(
                DataslotCreateMIR,
                target=initializer.id,
                type=initializer.type,
            ),
            type=call.callee.type,
        )
        call.args.insert(0, self._load(create.target, create.type))
        call.callee = self._load(initializer.id, initializer.type)
        return Lift((create,), call)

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

        use_stack = True  # TODO: impl decorator

        initializer = self._create_first_initializer(
            node,
            dataslot_initializer,
        )

        self.initializers[dataslot_initializer.id] = dataslot_initializer
        self.initializers[node.id] = (initializer, use_stack)

        self.ctx["mir_index"][node.id] = initializer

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
        if not isinstance(callee_type, DataslotRefType):
            return node

        dataslot_id = callee_type.dataslot_id
        dataslot = self.dataslots.get(dataslot_id)
        assert dataslot is not None

        assert isinstance(dataslot, DataslotMIR)

        initializer, use_stack = self.initializers.get(dataslot_id)
        assert isinstance(initializer, FunctionMIR)
        if use_stack:
            return self._create_custom_alloc_dataslot(node, initializer)

        node.callee = self._load(
            initializer.id,
            initializer.type,
        )

        return node
