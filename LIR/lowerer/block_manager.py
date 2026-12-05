from utils import RawIdAlloc

from ..lirs import BasicBlock, Instruction, Terminator
from .buffer import InstructionBuffer


class BlockManager:
    def __init__(self) -> None:
        self.blocks: list[BasicBlock] = []
        self.current_block: BasicBlock | None = None
        self.id_alloc = RawIdAlloc()

    def enter_block(self) -> BasicBlock:
        if self.current_block is not None:
            raise RuntimeError("Current block is not terminated")

        block = BasicBlock(id=self.id_alloc.alloc())
        self.current_block = block
        return block

    def terminate(self, terminator: Terminator) -> None:
        block = self._require_block()

        if block.terminated:
            raise RuntimeError("Block is already terminated")

        block.terminator = terminator
        self.blocks.append(block)
        self.current_block = None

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
