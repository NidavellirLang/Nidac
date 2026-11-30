from .resolver import TypeResolver
from .types import *

TypeResolver.from_regex(
    r"(?P<sign>[iu])(?P<bits>\d+)",
    type_cls=IntType,
    arguments={
        "bits": ("bits", int),
        "signed": ("sign", {"i": True, "u": False}),
    },
)

TypeResolver.from_regex(
    r"f(?P<bits>\d+)",
    type_cls=FloatType,
    arguments={
        "bits": ("bits", int),
    },
)

TypeResolver.from_str("bool", type_cls=BooleanType)

TypeResolver.from_str("str", type_cls=StringType)

# user friendly types
TypeResolver.from_str(
    "int",
    type_cls=IntType,
    default={"bits": 32, "signed": True},
)

TypeResolver.from_str(
    "float",
    type_cls=FloatType,
    default={"bits": 32},
)
