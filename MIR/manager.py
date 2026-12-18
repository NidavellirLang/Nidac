from .initial.converter import MIRConverter
from .analyses import AnalyzeWalkers


class MIRProcessor:
    def __init__(self, ctx):
        self.ctx = ctx
        self.lower = MIRConverter(ctx)
        self.analyzer = AnalyzeWalkers(ctx)

    def run(self, hirs):
        mirs = self.lower.lower_module(hirs)
        self.analyzer.run(mirs)
        return mirs
