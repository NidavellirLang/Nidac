from .intrinsic_types import *
from .registry import IntrinsicRegistry
from ..states.escape import EscapeState

IntrinsicRegistry(
    name="print",
    params=ParamsType(AnyType(), is_variadic=True),
    return_type=NoneType(),
    escape=EscapeState.NO_ESCAPE,
)

IntrinsicRegistry(
    name="range",
    params=ParamsType(OneOf(IntType), min_t=1, max_t=3),
    return_type=NoneType(),
    escape=EscapeState.NO_ESCAPE,
)

IntrinsicRegistry(
    name="input",
    params=ParamsType(OneOf(StringType), args_count=1),
    return_type=StringType(),
    escape=EscapeState.NO_ESCAPE,
)

IntrinsicRegistry(
    name="ord",
    params=ParamsType(OneOf(StringType), args_count=1),
    return_type=IntType(),
    escape=EscapeState.NO_ESCAPE,
)
