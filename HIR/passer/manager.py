from utils.rewriter import run_passes


class PassManager:
    def __init__(self, *passes):
        self.passes = passes

    def run(self, node, ctx=None):
        return run_passes(node, self.passes, ctx)
