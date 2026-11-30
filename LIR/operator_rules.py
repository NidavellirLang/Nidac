from language.types import Type, BooleanType
from dataclasses import dataclass
from .lirs import *


@dataclass(frozen=True)
class LIRRule:
    instruction: type | None = None
    result_type: "Type | str | None" = None


INT_OPS = {
    "+": LIRRule(instruction=AddLIR),
    "-": LIRRule(instruction=SubLIR),
    "*": LIRRule(instruction=MulLIR),
    "/": LIRRule(instruction=DivLIR),
    "%": LIRRule(instruction=ModLIR),
    "==": LIRRule(instruction=EqLIR, result_type=BooleanType()),
    "!=": LIRRule(instruction=NeLIR, result_type=BooleanType()),
    ">": LIRRule(instruction=GtLIR, result_type=BooleanType()),
    "<": LIRRule(instruction=LtLIR, result_type=BooleanType()),
    ">=": LIRRule(instruction=GeLIR, result_type=BooleanType()),
    "<=": LIRRule(instruction=LeLIR, result_type=BooleanType()),
    "or": LIRRule(instruction=OrLIR, result_type=BooleanType()),
    "and": LIRRule(instruction=AndLIR, result_type=BooleanType()),
}

# STR_OPS = {
#     "+": LIRRule(runtime="Nida_str_concat"),
#     "==": LIRRule(runtime="Nida_str_eq", result_type=BooleanType()),
#     "!=": LIRRule(runtime="Nida_str_ne", result_type=BooleanType()),
# }
