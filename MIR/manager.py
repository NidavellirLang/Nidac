from utils.rewriter import run_passes
from utils import SysArgs

from .analyses import AnalyzeWalkers
from .initial.converter import MIRConverter
from .passes import PASSES


class MIRProcessor:
    def __init__(self, ctx):
        self.ctx = ctx
        self.ctx.setdefault("mir_index", {})
        self.lower = MIRConverter(ctx)
        self.passes = PASSES
        self.analyzer = AnalyzeWalkers(ctx)

    def run(self, hirs):
        mirs = self.lower.lower_module(hirs)
        result = self.analyzer.run(mirs)
        if SysArgs.dump_mir_analysis_result:
            print("===== MIR Analysis Result =====")
            print(result)

        self.ctx["mir_analyze_result"] = result

        module = run_passes(mirs, self.passes, self.ctx)

        del self.ctx["mir_analyze_result"]

        return module
