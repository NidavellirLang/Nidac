from ..mirs.instructions import Alloca, Load, Store
from ..mirs.values import Argument, Constant, FunctionRef


class Allocator:
    def __init__(self, id_alloc, id_map):
        self.id_alloc = id_alloc
        self.id_map = id_map
        self._values = {}

    def _new_alloca(self, name, type):
        alloca = Alloca(type=type, id=self.id_alloc.alloc())
        self._values[alloca.id] = alloca
        self.id_map.define(name, alloca.id)

        return alloca

    def _resolve(self, name):
        return self._values[self.id_map.lookup(name)]

    def declare(self, name, type, value=None):
        """Declare ``name``; store ``value`` too when given.

        Returns ``[Alloca]`` or ``[Alloca, Store]``. The caller lowers
        ``value`` first, so the name is not yet bound while its own
        initializer runs.
        """

        alloca = self._new_alloca(name, type)
        instructions = [alloca]

        if value is not None:
            instructions.append(Store(pointer=alloca, value=value))

        return instructions

    def assign(self, name, value):
        """Store ``value`` into the existing slot for ``name``."""

        return [Store(pointer=self._resolve(name), value=value)]

    def load(self, name):
        """Current value of ``name``.

        Params come back as-is, functions as a fresh FunctionRef, and
        slots via a Load instruction.
        """

        value = self._resolve(name)

        if isinstance(value, Argument):
            return value

        if isinstance(value, FunctionRef):
            return self.func_ref(value.func_id, value.type)

        return Load(pointer=value, type=value.type, id=self.id_alloc.alloc())

    def define_function(self, name, func_id, type):
        """Register ``name`` as the function with id ``func_id`` (global scope)."""

        self._values[func_id] = self.func_ref(func_id, type)
        self.id_map.define_global(name, func_id)

        return func_id

    def param(self, name, type, index=-1):
        """Allocate and register a function parameter at ``index``."""

        arg = Argument(name=name, type=type, index=index, id=self.id_alloc.alloc())
        self._values[arg.id] = arg
        self.id_map.define(name, arg.id)

        return arg

    def func_ref(self, func_id, type):
        """Make a FunctionRef value for the function with id ``func_id``."""

        return FunctionRef(func_id=func_id, type=type, id=self.id_alloc.alloc())

    def constant(self, value, type):
        """Make a Constant value holding ``value``."""

        return Constant(value=value, type=type, id=self.id_alloc.alloc())

    def temp(self):
        return self.id_alloc.alloc()
