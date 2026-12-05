from utils.traversal import vc_args

from ..lirs import Alloca, Load, Module, Value
from .buffer import InstructionBuffer


@vc_args(ctx=True)
class LIRLowerer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.module: Module = None
        self.id_alloc = None
        self.scope_manager = None
        self.block_manager = None

    def on_start(self):
        self.module = self.ctx["lir_module"]
        self.id_alloc = self.ctx["lir_id_alloc"]
        self.scope_manager = self.ctx["lir_scope_manager"]
        self.block_manager = self.ctx["block_manager"]

    def alloc(self) -> int:
        return self.id_alloc.alloc()

    def materialize(self, value: Value, buffer: InstructionBuffer = None) -> Value:
        if not isinstance(value, Alloca):
            return value

        load = Load(pointer=value, type=value.type, id=self.alloc())

        if buffer is None:
            self.block_manager.add_instruction(load)
        else:
            buffer.append(load)

        return load
