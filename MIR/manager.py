from utils.rewriter import run_passes

from .analyses import AnalyzeWalkers
from .initial.converter import MIRConverter
from .passes import PASSES


class MIRProcessor:
    def __init__(self, ctx):
        self.ctx = ctx
        self.lower = MIRConverter(ctx)
        self.passes = PASSES
        self.analyzer = AnalyzeWalkers(ctx)

    def run(self, hirs):
        mirs = self.lower.lower_module(hirs)
        result = self.analyzer.run(mirs)
        module = run_passes(mirs, self.passes, self.ctx)

        return module
