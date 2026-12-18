from AST.base import *
from utils.errors import *


class GlobalEffectAnalayzer:
    """Collects global effects from raw AST before the main traversal.

    The symbol table is still empty during the pre-walk, so this
    analyzer never queries it to decide whether a name exists. The
    walker owns child iteration; handlers only record events:

    * module-level definitions into ``_module_defs`` (a top-level
      assignment is a module definition, not a global declaration);
    * each function's local names (args + declare/assign targets);
    * variable reads whose name is not a local of any enclosing
      function, i.e. potential global reads.

    ``finalize`` then applies everything in one batch: each
    ``global`` declaration is validated against the collected
    module definitions and recorded through the symbol table's
    global-effect API.
    """

    def __init__(self, ctx):
        self.ctx = ctx
        self.symbol_table = None
        self._module_defs = set()
        self._declared = set()
        self._reads = set()
        self._declarations = []
        self._frames = []

    def on_start(self):
        self.symbol_table = self.ctx["symbol_table"]
        self._module_defs = set()
        self._declared = set()
        self._reads = set()
        self._declarations = []
        self._frames = []

    # -- definitions ---------------------------------------------------

    def visit_StorageDeclarationAST(self, node):
        if isinstance(node.target, IdentifierAST):
            if not self._frames:
                self._module_defs.add(node.target.name)
            else:
                self._add_local(node.target.name)

    def visit_AssignAST(self, node):
        if isinstance(node.target, IdentifierAST):
            if not self._frames:
                self._module_defs.add(node.target.name)
            else:
                self._add_local(node.target.name)

    # -- functions -----------------------------------------------------

    def visit_FunctionAST(self, node):
        locals_ = set()

        for arg in node.args:
            if isinstance(arg, StorageDeclarationAST):
                locals_.add(arg.target.name)

        self._frames.append(locals_)
        self._declarations.append(node)

    def _add_local(self, name):
        if self._frames:
            self._frames[-1].add(name)

    # -- reads ----------------------------------------------------------

    def visit_VariableAST(self, node):
        # Only reads inside a function can be external/global reads.
        # Module-level reads are the module reading its own definitions
        # and must not mark them as declared globals.
        if not self._frames:
            return

        if all(node.name not in frame for frame in self._frames):
            self._reads.add(node.name)

    def exit_scope(self, node):
        if self._frames:
            self._frames.pop()

    # -- apply ----------------------------------------------------------

    def _declare_globals(self, node):
        first_executable = min(
            (stmt.line.line for stmt in node.body if stmt.line is not None),
            default=None,
        )

        for glob in node.globals:
            if first_executable is not None and glob.line.line > first_executable:
                raise NidavellirSyntaxError(
                    "global declaration must precede executable statements",
                    glob.line,
                )

            for target in glob.targets:
                if target.name not in self._module_defs:
                    raise NidavellirNameError(
                        f"Global variable '{target.name}' not found",
                        glob.line,
                    )

                self._declared.add(target.name)

    def finalize(self):
        table = self.symbol_table

        for node in self._declarations:
            self._declare_globals(node)
            prescope = table.prescopes.get(node.node_id)

            for glob in node.globals:
                for target in glob.targets:
                    if prescope is not None:
                        prescope.declare_global(target.name)
                    table.global_scope.declare_global(target.name)

        for name in sorted(self._reads):
            if name in self._module_defs:
                table.global_scope.declare_global(name)
