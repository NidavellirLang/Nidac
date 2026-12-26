from utils.rewriter import run_passes
from utils import SysArgs

from .analyses import AnalyzeWalkers
from .initial.converter import MIRConverter
from .passes import PRE_PASSES, POST_PASSES


class MIRProcessor:
    def __init__(self, ctx):
        self.ctx = ctx
        self.ctx.setdefault("mir_index", {})
        self.lower = MIRConverter(ctx)

        self.pre_passes = PRE_PASSES
        self.post_passes = POST_PASSES

        self.analyzer = AnalyzeWalkers(ctx)

    def pre_pass(self, mirs):
        pre_result = self.analyzer.pre_run(mirs)
        self.ctx["mir_analyze_result"] = pre_result

        return run_passes(mirs, self.pre_passes, self.ctx)

    def post_pass(self, pre_mirs, pre_result):
        post_result = self.analyzer.post_run(pre_mirs, pre_result)
        self.ctx["mir_analyze_result"] = post_result

        return run_passes(pre_mirs, self.post_passes, self.ctx)

    def run(self, hirs):
        mirs = self.lower.lower_module(hirs)
        pre_mirs = self.pre_pass(mirs)
        pre_result = self.ctx["mir_analyze_result"]
        if SysArgs.dump_mir_analysis_result:
            print("===== MIR Pre Analysis Result =====")
            print(pre_result)

        post_mirs = self.post_pass(pre_mirs, pre_result)
        if SysArgs.dump_mir_analysis_result:
            print("===== MIR Pre Analysis Result =====")
            print(self.ctx["mir_analyze_result"])

        del self.ctx["mir_analyze_result"]

        return post_mirs
