from .class_lowering import ClassLoweringPass
from .type_converts import TypeConvertPass
from .bound_methods import BoundMethodsPass

CLASSES_PASS = (ClassLoweringPass, TypeConvertPass, BoundMethodsPass)
