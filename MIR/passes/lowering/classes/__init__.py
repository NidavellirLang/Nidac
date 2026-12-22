from .class_lowering import ClassLoweringPass
from .type_converts import TypeConvertPass

CLASSES_PASS = (ClassLoweringPass, TypeConvertPass)
