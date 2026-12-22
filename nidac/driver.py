from utils import SysArgs, ExecutionTimer
from utils.errors import NidavellirFileNotFoundError, NidavellirNotImplementedError

from pathlib import Path

from AST import Parser
from semantic import SemanticElaboraton
from import_systems import ImportSystem
from type_systems import TypeSystem
from HIR import IRProcessor
from MIR import MIRProcessor
from LIR import LIRProcessor

from backend.C.CAST.transpiler.lir_visitor import LIRVisitor
from .gcc import compile_c_file, run_compiled_file
from .context import CompilerContext
import sys

sys.set_int_max_str_digits(0)


class Nidac:
    """Nidavellir compiler driver.

    Owns the pipeline state (AST -> HIR -> LIR -> CAST -> C -> binary) and
    exposes one entry point per stage so callers can stop anywhere in between.
    """

    def __init__(
        self,
        source: str = None,
        file_path: str = None,
        debug: bool = False,
    ):
        self.ctx = CompilerContext()

        self.source = source
        self.file_path = file_path
        self.debug = debug

        self.current_path = Path.cwd()

        self.asts = []
        self.imported_modules = []
        self.symbol_table = None

        self.hir = None
        self.mir = None
        self.lir = None

        self.cast = None
        self.final_c_code = None

    # ------------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------------

    def _print_time(self, timer: ExecutionTimer):
        if SysArgs.print_compile_time:
            timer.print()

    def compile(self):
        """Run the whole pipeline, honouring --stop-after and --no-binary-compile."""
        timer = ExecutionTimer()

        timer.start("Parser")
        self.parse()
        if SysArgs.stop_after == "ast" or SysArgs.stop_after == "lark-tree":
            return self._print_time(timer)

        timer.start("Import Systems")
        self.import_systems()

        timer.start("Semantic")
        self.semantic()
        if SysArgs.stop_after == "semantic":
            return self._print_time(timer)

        timer.start("Type Engine")
        self.type_def()
        if SysArgs.stop_after in ("type-engine", "type-tree"):
            return self._print_time(timer)

        timer.start("HIR Generator")
        self.HIRGen()
        if SysArgs.stop_after == "hir":
            return self._print_time(timer)

        timer.start("MIR Generator")
        self.MIRGen()
        if SysArgs.stop_after == "mir":
            return self._print_time(timer)

        timer.start("LIR Generator")
        self.LIRGen()
        if SysArgs.stop_after == "lir":
            return self._print_time(timer)

        timer.start("CAST Generator")
        self.CASTGen()
        if SysArgs.stop_after == "cast":
            return self._print_time(timer)

        timer.start("C Generator")
        self.emit_c11()
        if SysArgs.stop_after == "c":
            return self._print_time(timer)

        timer.start("Binary Compiler")
        if not SysArgs.no_binary_compile:
            self.compile_binary()

        self._print_time(timer)

    # ------------------------------------------------------------------
    # Frontend
    # ------------------------------------------------------------------

    def parse(self):
        if self.source is None:
            self.read_file()

        parser = Parser(self.source, self.ctx)

        self.asts = parser.run()
        if SysArgs.dump_ast and SysArgs.stop_after != "lark-tree":
            print("===== AST =====")
            print("\n\n".join(map(str, self.asts)))

        return self.asts

    def import_systems(self):
        root_path = Path.cwd()
        module_scanner = ImportSystem(root_path, self.asts)
        self.imported_modules = module_scanner.ordered_modules

    def semantic(self):
        if not self.asts:
            self.parse()

        self.visitor = SemanticElaboraton(self.ctx)
        self.symbol_table, self.symbol_tree = self.visitor.run(self.asts)

        if SysArgs.dump_symbol_tree:
            print("===== Symbol Table (Before Type Engine) =====")
            print("\n".join(map(str, self.symbol_tree)))

    def type_def(self):
        if self.symbol_table is None:
            self.semantic()

        TypeSystem(
            self.symbol_tree,
            self.ctx,
            optimization=SysArgs.optimize,
            dump_source=SysArgs.dump_type_engine,
        )

    # ------------------------------------------------------------------
    # Middleend
    # ------------------------------------------------------------------

    def HIRGen(self):
        hirp = IRProcessor(self.asts, self.ctx)
        self.hir = hirp.run()

        if SysArgs.dump_hir:
            print("===== HIR =====")
            print("\n".join(map(str, self.hir)))

    def MIRGen(self):
        assert self.hir
        mirp = MIRProcessor(self.ctx)
        self.mir = mirp.run(self.hir)

        if SysArgs.dump_mir:
            print("===== MIR =====")
            print("\n".join(map(str, self.mir)))

    def LIRGen(self):
        assert 0
        lir = LIRProcessor(self.hir, self.ctx)
        self.lir = lir.run()

        if SysArgs.dump_lir:
            print("===== LIR =====")
            print(self.lir)

    def CASTGen(self):
        if self.lir is None:
            self.LIRGen()

        self.cast = LIRVisitor(self.ctx).run([self.lir])

        if SysArgs.dump_cast:
            print("===== CAST =====")
            print(self.cast)

    # ------------------------------------------------------------------
    # Backend
    # ------------------------------------------------------------------

    def generate_dependencies_c_code(self):
        """Emit one C file + header per imported module into __nidacache__."""
        for module in self.imported_modules:
            if not module.lirs:
                continue

            # TODO: impl
            # extra_include = []
            # if module.dependencies:
            #     for dep in module.dependencies:
            #         if not dep.include_path:
            #             raise Exception(f"No include path for module '{dep.name}'")
            #         extra_include.append(dep.include_path.name)

            # c_gen = C_Gen(module.lirs, self.ctx)
            # module.c_code = c_gen.gen_from_list(module.lirs)
            # c_nodes = c_gen.c_nodes

            # h_gen = HeaderGenerator(module.name, c_nodes)
            # module.header_code = h_gen.gen_Header()

            c_path = module.path.parent / "__nidacache__" / f"{module.name}.c"
            c_header_path = module.path.parent / "__nidacache__" / f"{module.name}.h"

            module.include_path = c_header_path

            if not module.include_path.exists():
                module.include_path.parent.mkdir(parents=True, exist_ok=True)

            with open(c_path, "w") as f:
                f.write(module.c_code)

            with open(c_header_path, "w") as f:
                f.write(module.header_code)

            self.ctx.add_include_path(c_header_path.parent)
            self.ctx.add_c_header(c_header_path.name)
            self.ctx.add_c_source(c_path)

    def emit_c11(self):
        if self.cast is None:
            self.CASTGen()

        raise NidavellirNotImplementedError("CAST -> C emission not implemented")

    def compile_binary(self):
        if self.final_c_code is None:
            self.emit_c11()

        c_path = SysArgs.emit_c

        with open(c_path, "w") as f:
            f.write(self.final_c_code)

        compile_c_file(c_path, SysArgs.output, self.ctx)
        if not SysArgs.no_auto_run:
            self.run_binary(SysArgs.output)

    def run_binary(self, binary_path: str, args: list[str] = None):
        if self.final_c_code is None:
            self.emit_c11()

        run_compiled_file(binary_path, args)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def read_file(self):
        if self.file_path is None:
            raise NidavellirFileNotFoundError("No file path provided")

        path = Path(self.file_path).expanduser().resolve()

        try:
            with path.open("r", encoding="utf-8") as f:
                self.source = f.read()
        except FileNotFoundError:
            raise NidavellirFileNotFoundError(
                "Cannot find source file",
                file_path=str(path),
            ) from None
        except IsADirectoryError:
            raise NidavellirFileNotFoundError(
                "Source path points to a directory, not a file",
                file_path=str(path),
            ) from None

        self.file_path = str(path)

    @staticmethod
    def parse_from_source_code(source_code):
        parser = Parser(source_code)
        return parser.run()


SysArgs.nidac_ptr = Nidac
