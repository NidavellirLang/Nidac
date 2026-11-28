from semantic.symbol_types import Symbol
from utils.errors import NidavellirNotImplementedError
from utils.traversal import vc_args, v_args

from .base import BaseProcessor


@vc_args(ctx=True)
class BaseProcessor:
    __slots__ = ("ctx",)
    targets = ()

    def __init__(self, ctx):
        self.ctx = ctx
