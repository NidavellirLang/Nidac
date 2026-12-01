from dataclasses import dataclass
from utils import RawIdAlloc
from utils.tree_utils import TreeReprMixin

from ..lirs import LIR, Instruction, Terminator, LIRSequence


@dataclass(repr=False, slots=True, kw_only=True)
class Block(TreeReprMixin):
    id: int
    instructions: list[Instruction]
    terminator: Terminator | None = None


class BlockManager:
    def __init__(self):
        self.blocks: list[Block] = []
        self.current_block: Block | None = None
        self.id_alloc = RawIdAlloc()

    def enter_block(self) -> Block:
        if self.current_block is not None:
            raise RuntimeError("Current block is not terminated")

        block = Block(
            id=self.id_alloc.alloc(),
            instructions=[],
        )

        self.current_block = block
        return block

    def add_instruction(self, instruction: Instruction):
        block = self.current_block

        if block is None:
            raise RuntimeError("No block entered")

        block.instructions.append(instruction)

    def add_sequence(self, sequence: LIRSequence):
        block = self.current_block

        if block is None:
            raise RuntimeError("No block entered")

        block.instructions.extend(sequence.instructions)

    def terminate(self, terminator: Terminator):
        block = self.current_block

        if block is None:
            raise RuntimeError("No block entered")

        if block.terminator is not None:
            raise RuntimeError("Block is already terminated")

        block.terminator = terminator
        self.blocks.append(block)
        self.current_block = None

    def clear_and_get_blocks(self):
        blocks = self.blocks
        self.blocks = []
        return blocks
