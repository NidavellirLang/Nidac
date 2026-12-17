from utils.errors import NidavellirTypeError

from ....symbol_types import FunctionSymbol


class FunctionRegistrationAnalyzer:
    def __init__(self, ctx):
        self.ctx = ctx

    def get_id(self, ast):
        node_id = ast.node_id

        if node_id is None:
            raise NidavellirTypeError("Node id not found", ast.line)

        return node_id

    def visit_FunctionAST(self, node):
        table = self.ctx["symbol_table"]

        if (symbol := table.lookup_symbol_id(self.get_id(node))) is None:
            symbol = FunctionSymbol(ast_node=node, type=node.type, name=None)
            table.define_symbol_id(self.get_id(node), symbol)
            table.define_func_name(node.name.name, symbol)
