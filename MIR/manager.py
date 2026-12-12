from .lower import MIRLower


class MIRProcessor:
    def __init__(self, ctx):
        self.ctx = ctx
        self.lower = MIRLower(ctx)

    def run(self, hirs):
        return self.lower.lower_module(hirs)
