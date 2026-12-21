from .context_checker import ContextChecker
from .name_check import NameChecker
from .self_check import SelfCheck

AST_BOTTOM_UP_CHECKS = (ContextChecker, NameChecker, SelfCheck)
SYMBOL_WALK_CHECKS = ()
