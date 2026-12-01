class Scope:
    def __init__(self, parent=None):
        self.parent = parent
        self.keymap = {}

    def get(self, name):
        if name in self.keymap:
            return self.keymap[name]

        if self.parent is not None:
            return self.parent.get(name)

        raise KeyError(name)


class ScopeManager:
    def __init__(self):
        self.global_scope = Scope()
        self.current = self.global_scope

    def enter_scope(self):
        self.current = Scope(parent=self.current)
        return self.current

    def exit_scope(self):
        if self.current is self.global_scope:
            raise RuntimeError("Cannot exit global scope")

        self.current = self.current.parent

    def add(self, name, value):
        self.current.keymap[name] = value

    def add_function(self, name, function):
        self.global_scope.keymap[name] = function

    def get(self, name):
        return self.current.get(name)
