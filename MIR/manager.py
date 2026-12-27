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
        self.analyze_cache = {}

    def run_pass(self, mirs):
        for pas in self.passes:
            instance = pas() if isinstance(pas, type) else pas

            shared_specs = getattr(instance, "_shared_analyzers", ())
            isolated_specs = getattr(instance, "_isolated_analyzers", ())

            if shared_specs or isolated_specs:
                self.ctx["mir_analyze_result"] = self.analyzer.run_analyze(
                    shared_specs, isolated_specs, mirs, self.analyze_cache
                )

            mirs = instance.run(mirs, self.ctx)

        return mirs

    def run(self, hirs):
        mirs = self.lower.lower_module(hirs)
        result = self.run_pass(mirs)

        if SysArgs.dump_mir_analysis_result:
            print("===== MIR Analysis Result =====")
            print(self.ctx.get("mir_analyze_result"))

        self.ctx.pop("mir_analyze_result", None)

        return result
