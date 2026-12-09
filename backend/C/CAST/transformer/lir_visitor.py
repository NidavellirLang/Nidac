from utils.traversal import Traversal

from .pipeline import DEFAULT_VISITORS


class LIRVisitor(Traversal):
    PROCESSORS = DEFAULT_VISITORS
