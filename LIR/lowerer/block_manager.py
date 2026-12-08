from utils import RawIdAlloc

from ..lirs import *


class BlockManager:
    def __init__(self):
        self.blocks: list[BasicBlock] = []
        self.current_block: BasicBlock = None
        self.entry_block: BasicBlock = None
        self._loop_stack: list[tuple[BasicBlock, BasicBlock, BasicBlock]] = []
        self.id_alloc = RawIdAlloc()

    def create_block(self) -> BasicBlock:
        block = BasicBlock(id=self.id_alloc.alloc())
        self.blocks.append(block)
        return block

    def begin_function(self) -> BasicBlock:
        if self.current_block is not None:
            raise RuntimeError("Current block is not terminated")

        if self.entry_block is not None:
            raise RuntimeError("Function already begun")

        self.current_block = self.create_block()
        self.entry_block = self.current_block

        return self.current_block

    def end_function(self) -> tuple[list[BasicBlock], BasicBlock]:
        if self._loop_stack:
            raise RuntimeError("Unclosed loop at function end")

        if self.has_open_block():
            self.rreturn(None)

        return self.clear_and_get_blocks()

    def open_while(self) -> tuple[BasicBlock, BasicBlock, BasicBlock]:
        cond_block = self.create_block()
        body_block = self.create_block()
        next_block = self.create_block()

        if self.has_open_block():
            self.jump(cond_block)

        self.switch_block(cond_block)
        self._loop_stack.append((cond_block, body_block, next_block))

        return cond_block, body_block, next_block

    def close_while(self):
        if not self._loop_stack:
            raise RuntimeError("close_while without open_while")

        cond_block, body_block, next_block = self._loop_stack.pop()

        if self.has_open_block():
            self.jump(cond_block)

        self.switch_block(next_block)

    def break_loop(self):
        if not self._loop_stack:
            raise RuntimeError("break outside a loop")

        self.jump(self._loop_stack[-1][2])

    def continue_loop(self):
        if not self._loop_stack:
            raise RuntimeError("continue outside a loop")

        self.jump(self._loop_stack[-1][0])

    def ensure_open_block(self):
        # Previous statement closed its block (return/break/...);
        # dead code continues in a fresh unreachable block.
        if self.current_block is None:
            self.switch_block(self.create_block())

    def jump(self, target: Jump):
        self._require_block()

        jmp = Jump(target=target)

        self.current_block.terminator = jmp
        self.current_block = None

        return jmp

    def rreturn(self, value: Return):
        self._require_block()

        ret = Return(value=value)

        self.current_block.terminator = ret
        self.current_block = None

        return ret

    def branch(self, cond, true, false):
        self._require_block()

        br = Branch(condition=cond, true=true, false=false)

        self.current_block.terminator = br
        self.current_block = None

        return br

    def switch_block(self, block: BasicBlock):
        self.current_block = block

    def has_open_block(self) -> bool:
        return self.current_block is not None

    def clear_and_get_blocks(self) -> tuple[list[BasicBlock], BasicBlock]:
        blocks, entry_block = self.blocks, self.entry_block
        self.blocks = []
        self.entry_block = None
        self.current_block = None
        self._loop_stack.clear()
        return blocks, entry_block

    def add_instruction(self, instruction: Instruction):
        self._require_block().instructions.append(instruction)

    def _require_block(self) -> BasicBlock:
        block = self.current_block

        if block is None:
            raise RuntimeError("No block entered")

        if block.terminator is not None:
            raise RuntimeError("Cannot emit after a terminator")

        return block
