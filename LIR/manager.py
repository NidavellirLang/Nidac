from utils.traversal import Parent, Traversal
from .pipeline import DEFAULT_LOWERS, DEFAULT_PASSES


class HIRVisitor(Traversal):
    PROCESSORS = DEFAULT_LOWERS


class LIRProcessor:
    def __init__(self, HIRs, ctx):
        self.hirs = HIRs
        self.ctx = ctx

        self.module = None

    def run_lowers(self):
        self.visitor = HIRVisitor(ctx=self.ctx)
        self.visitor.run(self.hirs)
        if "lir_module" not in self.ctx:
            return []

        return self.ctx["lir_module"]

    def run_passes(self):
        pass

    def run(self):
        self.module = self.run_lowers()
        self.run_passes()
        return self.module
