from ...mirs import *
from language.types import *


class _Frame:
    __slots__ = ("blocks", "current_block", "entry_block", "loop_stack")

    def __init__(self):
        self.blocks: list[BlockMIR] = []
        self.current_block: BlockMIR | None = None
        self.entry_block: BlockMIR | None = None
        self.loop_stack: list[tuple[BlockMIR, BlockMIR, BlockMIR]] = []


class BlockManager:
    def __init__(self, id_alloc):
        self._frames: list[_Frame] = []
        self.id_alloc = id_alloc

    def _frame(self) -> _Frame:
        if not self._frames:
            raise RuntimeError("No active function")

        return self._frames[-1]

    def create_block(self) -> BlockMIR:
        frame = self._frame()

        block = BlockMIR(id=self.id_alloc.alloc())
        frame.blocks.append(block)

        return block

    def begin_function(self) -> BlockMIR:
        frame = _Frame()
        self._frames.append(frame)

        frame.current_block = self.create_block()
        frame.entry_block = frame.current_block

        return frame.current_block

    def end_function(self) -> tuple[list[BlockMIR], BlockMIR]:
        frame = self._frame()

        if frame.loop_stack:
            raise RuntimeError("Unclosed loop at function end")

        if frame.current_block is not None:
            self.rreturn()

        for block in frame.blocks:
            if not block.terminated:
                raise RuntimeError(f"Unterminated block: {block.id}")

        self._frames.pop()

        return frame.blocks, frame.entry_block

    # ---------------------------------------------------------
    # Loops
    # ---------------------------------------------------------

    def open_while(self):
        frame = self._frame()

        cond_block = self.create_block()
        body_block = self.create_block()
        next_block = self.create_block()

        if frame.current_block is not None:
            self.jump(cond_block)

        frame.current_block = cond_block
        frame.loop_stack.append((cond_block, body_block, next_block))

    def branch_while(self, cond: ExprMIR):
        frame = self._frame()

        if not frame.loop_stack:
            raise RuntimeError("branch_while without open_while")

        cond_block, body_block, next_block = frame.loop_stack[-1]

        self.branch(cond, body_block, next_block)
        frame.current_block = body_block

    def close_while(self):
        frame = self._frame()

        if not frame.loop_stack:
            raise RuntimeError("close_while without open_while")

        cond_block, _, next_block = frame.loop_stack.pop()

        if frame.current_block is not None:
            self.jump(cond_block)

        frame.current_block = next_block

    def break_loop(self):
        frame = self._frame()

        if not frame.loop_stack:
            raise RuntimeError("break outside a loop")

        self.jump(frame.loop_stack[-1][2])

    def continue_loop(self):
        frame = self._frame()

        if not frame.loop_stack:
            raise RuntimeError("continue outside a loop")

        self.jump(frame.loop_stack[-1][0])

    # ---------------------------------------------------------
    # Block management
    # ---------------------------------------------------------

    def ensure_open_block(self):
        """
        Previous statement terminated its block.
        Subsequent dead code continues in a new unreachable block.
        """
        frame = self._frame()

        if frame.current_block is None:
            frame.current_block = self.create_block()

    def add_instruction(self, instruction: StmtMIR):
        if isinstance(instruction, TerminatorMIR):
            raise TypeError("Terminators must be assigned through terminator methods")

        self._require_block(self._frame()).stmts.append(instruction)

    # ---------------------------------------------------------
    # Terminators
    # ---------------------------------------------------------

    def jump(self, target: BlockMIR) -> JumpMIR:
        frame = self._frame()
        block = self._require_block(frame)

        terminator = JumpMIR(target=target)

        block.terminator = terminator
        frame.current_block = None

        return terminator

    def rreturn(
        self,
        value: ExprMIR | None = None,
    ) -> ReturnTerminatorMIR:
        frame = self._frame()
        block = self._require_block(frame)
        if value is None:
            value = ConstantMIR(value=None, type=NoneType())

        terminator = ReturnTerminatorMIR(value=value)

        block.terminator = terminator
        frame.current_block = None

        return terminator

    def branch(self, cond: ExprMIR, true: BlockMIR, false: BlockMIR) -> BranchMIR:
        frame = self._frame()
        block = self._require_block(frame)

        terminator = BranchMIR(
            condition=cond,
            true=true,
            false=false,
        )

        block.terminator = terminator
        frame.current_block = None

        return terminator

    # ---------------------------------------------------------
    # Validation
    # ---------------------------------------------------------

    def _require_block(self, frame: _Frame) -> BlockMIR:
        block = frame.current_block

        if block is None:
            raise RuntimeError("No block entered")

        if block.terminated:
            raise RuntimeError(f"Cannot emit into terminated block: {block.id}")

        return block
