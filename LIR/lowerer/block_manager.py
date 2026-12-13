from language.types import NoneType

from ..lirs import *


class _Frame:
    """Per-function block state; nested functions push a new frame."""

    __slots__ = ("blocks", "current_block", "entry_block", "loop_stack")

    def __init__(self):
        self.blocks: list[BasicBlockLIR] = []
        self.current_block: BasicBlockLIR = None
        self.entry_block: BasicBlockLIR = None
        self.loop_stack: list[tuple[BasicBlockLIR, BasicBlockLIR, BasicBlockLIR]] = []


class BlockManager:
    def __init__(self, id_alloc):
        self._frames: list[_Frame] = []
        self.id_alloc = id_alloc

    def create_block(self) -> BasicBlockLIR:
        block = BasicBlockLIR(id=self.id_alloc.alloc())
        self._frames[-1].blocks.append(block)
        return block

    def begin_function(self) -> BasicBlockLIR:
        frame = _Frame()
        self._frames.append(frame)

        frame.current_block = self.create_block()
        frame.entry_block = frame.current_block

        return frame.current_block

    def end_function(self) -> tuple[list[BasicBlockLIR], BasicBlockLIR]:
        frame = self._frames[-1]

        if frame.loop_stack:
            raise RuntimeError("Unclosed loop at function end")

        if frame.current_block is not None:
            self.rreturn(
                ConstantLIR(value=None, type=NoneType(), id=self.id_alloc.alloc())
            )

        self._frames.pop()

        return frame.blocks, frame.entry_block

    def open_while(self):
        cond_block = self.create_block()
        body_block = self.create_block()
        next_block = self.create_block()

        frame = self._frames[-1]

        if frame.current_block is not None:
            self.jump(cond_block)

        frame.current_block = cond_block
        frame.loop_stack.append((cond_block, body_block, next_block))

    def branch_while(self, cond):
        frame = self._frames[-1]
        cond_block, body_block, next_block = frame.loop_stack[-1]

        self.branch(cond, body_block, next_block)

        frame.current_block = body_block

    def close_while(self):
        frame = self._frames[-1]

        if not frame.loop_stack:
            raise RuntimeError("close_while without open_while")

        cond_block, body_block, next_block = frame.loop_stack.pop()

        if frame.current_block is not None:
            self.jump(cond_block)

        frame.current_block = next_block

    def break_loop(self):
        frame = self._frames[-1]

        if not frame.loop_stack:
            raise RuntimeError("break outside a loop")

        self.jump(frame.loop_stack[-1][2])

    def continue_loop(self):
        frame = self._frames[-1]

        if not frame.loop_stack:
            raise RuntimeError("continue outside a loop")

        self.jump(frame.loop_stack[-1][0])

    def ensure_open_block(self):
        # Previous statement closed its block (return/break/...);
        # dead code continues in a fresh unreachable block.
        frame = self._frames[-1]

        if frame.current_block is None:
            frame.current_block = self.create_block()

    def jump(self, target: JumpLIR):
        frame = self._frames[-1]
        block = self._require_block(frame)

        jmp = JumpLIR(target=target)

        block.terminator = jmp
        frame.current_block = None

        return jmp

    def rreturn(self, value: ReturnLIR):
        frame = self._frames[-1]
        block = self._require_block(frame)

        ret = ReturnLIR(value=value)

        block.terminator = ret
        frame.current_block = None

        return ret

    def branch(self, cond, true, false):
        frame = self._frames[-1]
        block = self._require_block(frame)

        br = BranchLIR(condition=cond, true=true, false=false)

        block.terminator = br
        frame.current_block = None

        return br

    def add_instruction(self, instruction: InstructionLIR):
        self._require_block(self._frames[-1]).instructions.append(instruction)

    def _require_block(self, frame: _Frame) -> BasicBlockLIR:
        block = frame.current_block

        if block is None:
            raise RuntimeError("No block entered")

        if block.terminator is not None:
            raise RuntimeError("Cannot emit after a terminator")

        return block
