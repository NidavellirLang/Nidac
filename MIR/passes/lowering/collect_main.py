from language.types import FunctionRefType, IntType

from ...mirs import *
from ...mirs.base import ModuleMIR


class CollectMainPass:
    """Assemble top-level MIR statements into a ``main`` function.

    Module-level definitions (functions, classes, dataslots) stay at
    module level in their original relative order. Every other
    top-level statement is program-entry code: it moves into the main
    function body, ahead of any statements the user wrote there.

    Runs as a list-level pass (not a node rewriter): the unit of work
    is the top-level statement list itself.
    """

    module_types = (FunctionMIR, ClassMIR, DataslotMIR)

    def run(self, mirs, ctx=None):
        if isinstance(mirs, ModuleMIR):
            return mirs

        definitions = []
        main_stmts = []

        for stmt in mirs:
            target = definitions if isinstance(stmt, self.module_types) else main_stmts
            target.append(stmt)

        mains = [
            fn
            for fn in definitions
            if isinstance(fn, FunctionMIR) and fn.is_main
        ]

        if len(mains) > 1:
            raise RuntimeError("Multiple main functions at module level")

        if mains:
            if main_stmts:
                mains[0].body = [*main_stmts, *mains[0].body]

            return definitions

        definitions.append(self._create_main(main_stmts, ctx))

        return definitions

    def _create_main(self, main_stmts, ctx):
        if ctx is None or "id_alloc" not in ctx:
            raise RuntimeError("CollectMainPass requires ctx with id_alloc")

        int_type = IntType(bits=32, signed=True)
        main_id = ctx["id_alloc"].alloc()

        body = list(main_stmts)

        if not body or not isinstance(body[-1], ReturnMIR):
            body.append(ReturnMIR(value=ConstantMIR(value=0, type=int_type)))

        main = FunctionMIR(
            id=main_id,
            args=[],
            body=body,
            type=FunctionRefType(
                return_type=int_type, function_id=main_id, args_type=[]
            ),
            is_main=True,
        )

        ctx.setdefault("mir_index", {})[main.id] = main

        return main
