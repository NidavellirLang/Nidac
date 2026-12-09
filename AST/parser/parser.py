from pathlib import Path
from utils import SysArgs
from utils.errors import NidavellirError
from .syntax_error import to_syntax_error
from .transformer import ASTTranslator

from .lark_loader import LarkLoader

class NidaIndenter(LarkLoader.Indenter):
    NL_type = "_NEWLINE"
    OPEN_PAREN_types = ["LPAR"]
    CLOSE_PAREN_types = ["RPAR"]
    INDENT_type = "_INDENT"
    DEDENT_type = "_DEDENT"
    tab_len = 4


class Parser:

    def __init__(self, source_code, ctx):
        if not source_code:
            raise ValueError("Source code cannot be empty")

        self.grammar_path = SysArgs.grammar_path
        if self.grammar_path is None:
            self.grammar_path = Path(__file__).parent / "grammar.lark"

        self.source_code = source_code
        self.ctx = ctx
        self.id_alloc = ctx["id_alloc"]

        self.ast_tree = None
        self.lark_tree = None
        self.parser = None
        self.transformer = ASTTranslator(
            visit_tokens=True, id_alloc=self.id_alloc, source=self.source_code
        )

    def error(self, error):
        if isinstance(error, NidavellirError):
            raise error

        raise to_syntax_error(error, self.source_code) from error

    def _wants_lark_tree(self):
        return SysArgs.dump_lexer_tree or SysArgs.stop_after == "lark-tree"

    def get_parser_arguments(self):
        args = {
            "propagate_positions": True,
            "postlex": NidaIndenter(),
        }
        if not self._wants_lark_tree():
            # Fast path: embedded transformer, parse() returns the AST
            # directly and no raw Lark tree is built just to discard it.
            # Only the -dplt / -sta lark-tree path leaves it out so the
            # raw tree survives.
            args["transformer"] = self.transformer

        return args

    def _finish(self, result):
        if self._wants_lark_tree():
            self.lark_tree = result
            print("===== Lark Tree =====")
            print(result.pretty())
            if SysArgs.stop_after == "lark-tree":
                # Stop before the transformer: result stays the raw tree.
                return result
            result = self.transformer.transform(result)

        self.ast_tree = result
        return self.ast_tree

    def parse_dynamic(self):
        self.parser = LarkLoader.Lark.open(
            str(self.grammar_path),
            parser="lalr",
            lexer="basic",
            start="start",
            maybe_placeholders=False,
            **self.get_parser_arguments()
        )
        try:
            return self._finish(self.parser.parse(self.source_code))
        except Exception as e:
            self.error(e)

    def parse_standalone(self):
        self.parser = LarkLoader.Lark_StandAlone(**self.get_parser_arguments())

        try:
            return self._finish(self.parser.parse(self.source_code))
        except Exception as e:
            self.error(e)

    def run(self):
        is_standalone = LarkLoader.is_standalone
        if is_standalone:
            return self.parse_standalone()
        else:
            return self.parse_dynamic()
