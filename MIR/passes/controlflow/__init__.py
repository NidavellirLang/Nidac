from .build_cfg_pass import BuildCFGPass

CONTROLFLOW_PASSES = (BuildCFGPass,)

__all__ = [
    "BuildCFGPass",
    "CONTROLFLOW_PASSES",
]
