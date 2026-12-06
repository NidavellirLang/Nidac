from utils import RawIdAlloc

from ..lirs import *
from .buffer import InstructionBuffer


class BlockManager:
    def __init__(self) -> None:
        self.blocks: list[BasicBlock] = []
        self.current_block: BasicBlock | None = None
        self.id_alloc = RawIdAlloc()

    def create_block(self) -> BasicBlock:
        return BasicBlock(id=self.id_alloc.alloc())

    def enter_block(self) -> BasicBlock:
        if self.current_block is not None:
            raise RuntimeError("Current block is not terminated")

        # block = BasicBlock(id=self.id_alloc.alloc())
        self.current_block = self.create_block()
        return self.current_block

    def register_current_block(self):
        self.blocks.append(self.current_block)

    def jump(self, target: Jump):
        self._require_block()
        self._require_not_terminated()

        jmp = Jump(target=target)

        self.current_block.terminator = jmp
        self.register_current_block()
        self.current_block = None

        return jmp

    def rreturn(self, value: Return):
        self._require_block()
        self._require_not_terminated()

        ret = Return(value=value)

        self.current_block.terminator = ret
        self.register_current_block()
        self.current_block = None

        return ret

    def branch(self, cond, true, false):
        self._require_block()
        self._require_not_terminated()

        br = Branch(condition=cond, true=true, false=false)

        self.current_block.terminator = br
        self.register_current_block()
        self.current_block = None

        return br

    def switch_block(self, block: BasicBlock) -> None:
        self.current_block = block

    def has_open_block(self) -> bool:
        return self.current_block is not None

    def clear_and_get_blocks(self) -> list[BasicBlock]:
        blocks = self.blocks
        self.blocks = []
        return blocks

    def add_instruction(self, instruction: Instruction) -> None:
        self._require_block().instructions.append(instruction)

    def add_sequence(self, sequence: InstructionBuffer) -> None:
        self._require_block().instructions.extend(sequence.instructions)

    def _require_block(self) -> BasicBlock:
        block = self.current_block

        if block is None:
            raise RuntimeError("No block entered")

        if block.terminated:
            raise RuntimeError("Cannot emit after a terminator")

        return block

    def _require_not_terminated(self):
        if self.current_block.terminated:
            raise RuntimeError("Cannot emit after a terminator")
