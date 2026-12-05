from .intrinsic_types import *
from .registry import IntrinsicRegistry

IntrinsicRegistry(
    name="print",
    params=ParamsType(AnyType(), is_variadic=True),
    return_type=NoneType(),
)

IntrinsicRegistry(
    name="range",
    params=ParamsType(OneOf(IntType), min_t=1, max_t=3),
    return_type=NoneType(),
)

IntrinsicRegistry(
    name="input",
    params=ParamsType(OneOf(StringType), args_count=1),
    return_type=StringType(),
)

IntrinsicRegistry(
    name="ord",
    params=ParamsType(OneOf(StringType), args_count=1),
    return_type=IntType(),
)
