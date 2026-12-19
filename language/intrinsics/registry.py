from .keys import IntrinsicDefinition
from ..types import IntrinsicCallableType, Type
from ..states.escape import EscapeState
from .intrinsic_types import ParamsType
from utils import instantiate


@instantiate
class IntrinsicRegistry:
    def __init__(self):
        self._registry = {}

    @staticmethod
    def _create_definition(
        name: str, params: ParamsType, return_type: Type, escape: dict | EscapeState
    ):
        return IntrinsicDefinition(
            name=name,
            type=IntrinsicCallableType(
                params=params,
                return_type=return_type,
            ),
            escape=escape,
        )

    def __call__(
        self,
        name: str,
        params: ParamsType,
        return_type: Type,
        escape: dict | EscapeState,
    ):
        if name is None or params is None or return_type is None:
            raise ValueError("IntrinsicRegistry requires name, params and return_type")

        if name in self._registry:
            raise ValueError(f"Intrinsic '{name}' is already registered")

        definition = self._create_definition(name, params, return_type, escape)
        self._registry[name] = definition
        return definition

    def __contains__(self, name: str):
        return name in self._registry

    def __getitem__(self, name: str) -> IntrinsicDefinition:
        return self._registry[name]

    def __iter__(self):
        return iter(self._registry.values())

    def __len__(self):
        return len(self._registry)
