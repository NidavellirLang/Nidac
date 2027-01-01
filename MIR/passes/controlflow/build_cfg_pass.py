from utils import VisitDispatcher
from utils.rewriter import Rewriter

from ...mirs.base import StmtMIR
from ...mirs.blocks import BlockMIR
from ...mirs.stmts import FunctionCFGMIR, FunctionMIR, IfMIR, ReturnMIR
from .block_manager import BlockManager


class BuildCFGPass(VisitDispatcher, Rewriter):
    targets = (FunctionMIR,)
    statement_types = (StmtMIR,)

    def __post_init__(self, *a):
        self.block_manager = BlockManager(self.ctx["id_alloc"])

    def visit_FunctionMIR(self, node):
        self.block_manager.begin_function()

        self.lower_suite(node.body)

        blocks, entry_block = self.block_manager.end_function()

        cfg_node = FunctionCFGMIR(
            id=node.id,
            args=node.args,
            blocks=blocks,
            entry_block=entry_block,
            type=node.type,
            is_main=node.is_main,
        )

        mir_index = self.ctx.get("mir_index")

        if mir_index is not None:
            mir_index[node.id] = cfg_node

        return cfg_node

    def lower_suite(self, stmts):
        for stmt in stmts:
            if stmt is None:
                continue

            self.block_manager.ensure_open_block()
            self.lower_stmt(stmt)

    def lower_stmt(self, stmt):
        if isinstance(stmt, IfMIR):
            self.lower_if(stmt)
        elif isinstance(stmt, ReturnMIR):
            self.block_manager.rreturn(stmt.value)
        elif isinstance(stmt, FunctionMIR):
            raise RuntimeError("CFG builder does not descend into nested FunctionMIR")
        else:
            self.block_manager.add_instruction(stmt)

    def lower_if(self, stmt):
        then_block = self.block_manager.create_block()
        false_block = self.block_manager.create_block()
        merge_block = self.block_manager.create_block()

        self.block_manager.branch(stmt.condition, then_block, false_block)

        self._enter(then_block)
        self.lower_suite(stmt.then)

        if self._current() is not None:
            self.block_manager.jump(merge_block)

        self._enter(false_block)
        self.lower_suite(stmt.false)

        if self._current() is not None:
            self.block_manager.jump(merge_block)

        self._enter(merge_block)

    def _enter(self, block: BlockMIR):
        self.block_manager._frame().current_block = block

    def _current(self) -> BlockMIR | None:
        return self.block_manager._frame().current_block
