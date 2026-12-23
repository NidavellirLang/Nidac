from utils.rewriter import Rewriter
from utils import VisitDispatcher

from ....mirs import *


class BoundMethodsPass(VisitDispatcher, Rewriter):
    targets = ()
