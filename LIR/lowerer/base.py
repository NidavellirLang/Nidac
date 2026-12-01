from ..lirs import *
from utils.traversal import vc_args
from utils.errors import *
from utils import RawIdAlloc


@vc_args(ctx=True)
class LIRLowerer:

    def __init__(self, ctx):
        self.ctx = ctx
        self.module = None
        self.id_alloc = None
        self.scope_manager = None
        self.block_manager = None

    def on_start(self):
        self.module = self.ctx["lir_module"]
        self.id_alloc = self.ctx["lir_id_alloc"]
        self.scope_manager = self.ctx["lir_scope_manager"]

        self.block_manager = self.ctx["block_manager"]

    def alloc(self):
        return self.id_alloc.alloc()

    def resolve_argument(self, arg, sequence):
        if isinstance(arg, Instruction):
            load = Load(
                pointer=arg,
                type=arg.type,
                id=self.alloc(),
            )
            sequence.append(load)
            return load

        return arg
