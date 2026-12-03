from .keys import QueryKey
from .query import QueryState
from typing import Any


class QueryContext:
    def __init__(self):
        self.cache: dict[QueryKey, Any] = {}
        self.states: dict[QueryKey, QueryState] = {}

    def cache_read(self, key: QueryKey) -> Any:
        return self.cache.get(key)

    def cache_write(self, key, value):
        self.cache[key] = value

    def get_state(self, key):
        return self.states.get(key)

    def set_state(self, key, state):
        self.states[key] = state
