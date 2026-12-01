from .expressions import Expressions
from .statements import Statements
from .main import LIRLowererMain


def get_lowers():
    return (LIRLowererMain, Statements, Expressions)
