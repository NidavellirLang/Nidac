from .context_checker import ContextChecker
from .name_check import NameChecker

AST_BOTTOM_UP_CHECKS = (ContextChecker, NameChecker)
SYMBOL_WALK_CHECKS = ()
