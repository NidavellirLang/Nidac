from .lowerer.lir_walker import LIRWalker


class LIRProcessor:
    def __init__(self, hirs, ctx):
        self.hirs = hirs
        self.ctx = ctx

        self.module = None

    def run_lowers(self):
        self.ctx["hirs"] = self.hirs

        lowerer = LIRWalker(self.ctx)
        self.module = lowerer.lower_module(self.hirs)

        return self.module

    def run_passes(self):
        pass

    def run(self):
        self.module = self.run_lowers()
        self.run_passes()
        return self.module
