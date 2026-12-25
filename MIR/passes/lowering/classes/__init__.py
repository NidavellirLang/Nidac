from .class_lowering import ClassLoweringPass
from .bound_methods import BoundMethodsPass

CLASSES_PASS = (ClassLoweringPass, BoundMethodsPass)
