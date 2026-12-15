from .context_checker import ContextChecker
from .global_access_checker import GlobalAccessChecker

AST_BOTTOM_UP_CHECKS = (ContextChecker,)
SYMBOL_WALK_CHECKS = (GlobalAccessChecker,)
