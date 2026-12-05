from utils.traversal import Traversal

from .pipeline import DEFAULT_LOWERS, DEFAULT_PASSES


class LoweringTraversal(Traversal):
    PROCESSORS = DEFAULT_LOWERS


class LIRProcessor:
    def __init__(self, hirs, ctx):
        self.hirs = hirs
        self.ctx = ctx

        self.module = None

    def run_lowers(self):
        self.ctx["hirs"] = self.hirs

        self.visitor = LoweringTraversal(ctx=self.ctx)
        self.visitor.run(self.hirs)

        return self.ctx.get("lir_module", [])

    def run_passes(self):
        pass

    def run(self):
        self.module = self.run_lowers()
        self.run_passes()
        return self.module
