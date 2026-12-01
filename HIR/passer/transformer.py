"""HIR shim over :mod:`utils.rewriter`.

The rewrite engine is layer agnostic and lives in ``utils.rewriter``; this
module keeps the historical import path and the HIR-specific ``Child``.
"""

from ..irs import Child
from utils.rewriter import (
    Remove,
    ReplaceMany,
    RewriteContractError,
    Rewriter,
    child_specs,
    is_node,
    run_passes,
)

PassContractError = RewriteContractError
IRTransform = Rewriter


def run_transforms(root, passes, ctx=None):
    """Deprecated alias of :func:`utils.rewriter.run_passes`."""

    return run_passes(root, passes, ctx)


__all__ = [
    "Child",
    "IRTransform",
    "PassContractError",
    "Remove",
    "ReplaceMany",
    "RewriteContractError",
    "Rewriter",
    "child_specs",
    "is_node",
    "run_passes",
    "run_transforms",
]
