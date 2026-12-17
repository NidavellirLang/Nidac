from .lark_loader import LarkLoader
from ..base import *
from .parse_nodes import *
from utils.errors import *
from language import BinaryOp, UnaryOp
from language.literals.strings import StringLiteralDecoder

Token = LarkLoader.Token
Tree = LarkLoader.Tree


def number(value):
    try:
        return int(value)
    except ValueError:
        try:
            return float(value)
        except ValueError:
            return None


class ASTTranslator(LarkLoader.Transformer):
    def __init__(self, id_alloc=None, source=None, **kwargs):
        super().__init__(**kwargs)
        self.id_alloc = id_alloc
        self.source = source

    # ---------------------
    # ------ Helpers ------
    # ---------------------

    def alloc_id(self):
        return self.id_alloc.alloc()

    def _get_line(self, node):
        if isinstance(node, Token):
            return self._token_line(node)

        if isinstance(node, (BinaryOp, UnaryOp)):
            raise TypeError(
                f"Operator {node!r} has no source position; pass its operand instead"
            )

        if not hasattr(node, "line"):
            raise TypeError(f"Expected AST node, got {type(node).__name__}: {node!r}")

        return node.line

    def _token_line(self, token):
        if isinstance(token, AST):
            return token.line

        return Line(
            source=self.source,
            line=token.line,
            col_start=token.column - 1,
            col_end=token.end_column - 1,
        )

    def _span_line(self, start, end):
        start_line = self._get_line(start)
        end_line = self._get_line(end)

        return Line(
            source=self.source,
            line=start_line.line,
            col_start=start_line.col_start,
            col_end=end_line.col_end,
        )

    # ---------------------
    # ----- BinaryOps -----
    # ---------------------

    def ADD(self, _):
        return BinaryOp.ADD

    def SUB(self, _):
        return BinaryOp.SUB

    def MUL(self, _):
        return BinaryOp.MUL

    def DIV(self, _):
        return BinaryOp.DIV

    def MOD(self, _):
        return BinaryOp.MOD

    def EQ(self, _):
        return BinaryOp.EQ

    def NE(self, _):
        return BinaryOp.NOT_EQ

    def LT(self, _):
        return BinaryOp.LT

    def GT(self, _):
        return BinaryOp.GT

    def LE(self, _):
        return BinaryOp.LT_EQ

    def GE(self, _):
        return BinaryOp.GT_EQ

    def AND(self, _):
        return BinaryOp.AND

    def OR(self, _):
        return BinaryOp.OR

    def IS(self, _):
        return BinaryOp.IS

    def NOT(self, _):
        return UnaryOp.NOT

    def IN(self, _):
        return BinaryOp.IN

    COMPARE_OP_MAP = {
        "is": BinaryOp.IS,
        "is not": BinaryOp.IS_NOT,
        "==": BinaryOp.EQ,
        "!=": BinaryOp.NOT_EQ,
        "<": BinaryOp.LT,
        ">": BinaryOp.GT,
        "<=": BinaryOp.LT_EQ,
        ">=": BinaryOp.GT_EQ,
        "in": BinaryOp.IN,
        "not in": BinaryOp.NOT_IN,
    }

    OP_TOKEN_MAP = {
        BinaryOp.IS: "is",
        BinaryOp.IS_NOT: "is not",
        BinaryOp.EQ: "==",
        BinaryOp.NOT_EQ: "!=",
        BinaryOp.LT: "<",
        BinaryOp.GT: ">",
        BinaryOp.LT_EQ: "<=",
        BinaryOp.GT_EQ: ">=",
        BinaryOp.IN: "in",
        BinaryOp.NOT_IN: "not in",
        BinaryOp.AND: "and",
        BinaryOp.OR: "or",
        BinaryOp.ADD: "+",
        BinaryOp.SUB: "-",
        UnaryOp.NOT: "not",
        UnaryOp.POS: "+",
        UnaryOp.NEG: "-",
    }

    UNARY_OP_MAP = {
        "+": UnaryOp.POS,
        "-": UnaryOp.NEG,
        "not": UnaryOp.NOT,
        "~": UnaryOp.INVERT,
    }

    def _to_enum(self, enum_cls, op, node):
        if isinstance(op, enum_cls):
            return op

        if isinstance(op, Token):
            op = str(op)

        mapping = self.COMPARE_OP_MAP if enum_cls is BinaryOp else self.UNARY_OP_MAP
        if not isinstance(op, str):
            op = self.OP_TOKEN_MAP.get(op, op)
        result = mapping.get(op)
        if result is None:
            raise NidavellirSyntaxError(
                f"Invalid {enum_cls.__name__}: {op}", self._get_line(node)
            )

        return result

    # ---------------------
    # ----- Transforms ----
    # ---------------------

    def start(self, children):
        return children

    def expr(self, children):
        return children[0]

    def NUMBER(self, token):
        value = number(token)
        if value is None:
            raise NidavellirSyntaxError(
                f"Invalid number literal: {token}",
                line=self._token_line(token),
            )

        return self._create(NumberAST, token, value=value)

    def STRING(self, token):
        return self._create(
            StringAST,
            token,
            value=StringLiteralDecoder.decode(str(token)),
        )

    def name(self, children):
        return children[0]

    def var_target(self, children):
        token = children[0]

        return IdentifierAST(
            name=str(token),
            node_id=self.alloc_id(),
            line=self._token_line(token),
        )

    def member_name(self, children):
        return self.var_target(children)

    def var_ref(self, children):
        token = children[0]

        return VariableAST(
            name=str(token),
            node_id=self.alloc_id(),
            line=self._token_line(token),
        )

    def _build_target(self, target):
        if isinstance(target, Tree):
            return self.visit(target)

        return target

    def arguments(self, children):
        return list(children)

    def _create(self, cls, start, end=None, **kwargs):
        return cls(
            **kwargs,
            node_id=self.alloc_id(),
            line=(
                self._span_line(start, end)
                if end is not None
                else self._get_line(start)
            ),
        )

    def _line(self, start, end=None):
        if end is None:
            return self._get_line(start)

        return self._span_line(start, end)

    def global_declare(self, children):
        return self._create(
            GlobalAccessAST, children[0], children[-1], targets=children
        )

    def call(self, children):
        target = children[0]
        arguments = children[1] if len(children) > 1 else []

        end = arguments[-1] if arguments else target

        return self._create(
            CallAST,
            target,
            end,
            target=target,
            arguments=arguments,
        )

    def func_name(self, children):
        token = children[0]

        return IdentifierAST(
            name=str(token),
            node_id=self.alloc_id(),
            line=self._token_line(token),
        )

    def type_name(self, children):
        return children[0]

    def named_type(self, children):
        name, *pointers = children
        return self._create(
            NamedTypeAST,
            name,
            name=str(name),
            pointers=len(pointers),
        )

    def function_type(self, children):
        ret = params = None
        if len(children) == 1:
            ret = children[0]
        elif len(children) == 2:
            ret, params = children
        else:
            raise NidavellirSyntaxError(
                "Invalid function type", self._get_line(children[0])
            )

        return self._create(
            FuncTypeAST,
            ret,
            ret=ret,
            params=list(params.children) if params is not None else [],
        )

    def type_spec(self, children):
        return children[0]

    def func_args(self, children):
        return FuncArgs(list(children))

    def param_name(self, children):
        return children[0]

    def _create_func_param(self, args):
        formatted_args = []
        for arg in args:
            child = arg.children
            if len(child) == 2:
                type, name = child
            elif len(child) == 1:
                name = child[0]
                type = None
            else:
                raise NidavellirSyntaxError(
                    "Invalid function argument", self._get_line(arg)
                )

            identifier = self._create(IdentifierAST, name, name=str(name))
            formatted_args.append(
                self._create(
                    StorageDeclarationAST,
                    type or identifier,
                    identifier,
                    target=identifier,
                    type=type,
                )
            )

        return formatted_args

    def suite(self, children):
        return Body(children)

    def for_stmt(self, children):
        if isinstance(children[0], TypeAST):
            type, target, _, source, body = children
        else:
            target, _, source, body = children
            type = None

        formatted_target = self._create(
            StorageDeclarationAST,
            target,
            target=target,
            type=type,
        )

        return self._create(
            ForAST,
            formatted_target,
            body.body[-1],
            target=formatted_target,
            source=source,
            body=body.body,
        )

    def return_stmt(self, children):
        if len(children) == 1:
            return self._create(ReturnAST, start=children[0], value=None)
        elif len(children) == 2:
            return self._create(
                ReturnAST, start=children[0], end=children[1], value=children[1]
            )
        else:
            raise NidavellirSyntaxError(
                "Invalid return statement", self._get_line(children[0])
            )

    def break_stmt(self, children):
        return self._create(BreakAST, start=children[0])

    def continue_stmt(self, children):
        return self._create(ContinueAST, start=children[0])

    def else_clause(self, children):
        body = children[0]
        return self._create(
            ElseAST,
            body.body[-1],
            body=body.body,
        )

    def elif_clause(self, children):
        cond = children[0]
        body = children[1]
        return self._create(ElifAST, cond, body.body[-1], cond=cond, body=body.body)

    def if_stmt(self, children):
        cond = children[0]
        body = children[1]
        elifs = []
        elses = None

        for child in children[2:]:
            if isinstance(child, ElifAST):
                elifs.append(child)
            elif isinstance(child, ElseAST):
                if elses is not None:
                    raise NidavellirSyntaxError(
                        "Multiple else clauses", self._get_line(child)
                    )

                elses = child
            else:
                raise NidavellirSyntaxError(f"Invalid if statement {child}")

        return self._create(
            IfAST,
            cond,
            body.body[-1],
            cond=cond,
            body=body.body,
            elifs=elifs,
            elses=elses,
        )

    def _binary_op(self, children):
        left, op, right = children
        op = self._to_enum(BinaryOp, op, left)

        return self._create(
            BinaryOpAST,
            left,
            right,
            left=left,
            right=right,
            op=op,
        )

    def or_expr(self, children):
        return self._binary_op(children)

    def and_expr(self, children):
        return self._binary_op(children)

    def sum_expr(self, children):
        return self._binary_op(children)

    def comparison(self, children):
        return self._binary_op(children)

    def comparison_op(self, children):
        parts = [self.OP_TOKEN_MAP.get(child, child) for child in children]
        op = " ".join(str(part) for part in parts)

        result = self.COMPARE_OP_MAP.get(op)
        if result is None:
            raise NidavellirSyntaxError(f"Invalid comparison operator: {op}")

        return result

    def unary_op(self, children):
        op, operand = children
        op = self._to_enum(UnaryOp, op, operand)

        return self._create(
            UnaryOpAST,
            operand,
            right=operand,
            op=op,
        )

    def logical_not(self, children):
        return self.unary_op(children)

    def term(self, children):
        return self._binary_op(children)

    def _boolean(self, start, value: bool):
        return self._create(BooleanAST, start=start, value=value)

    def true(self, children):
        return self._boolean(children[0], True)

    def false(self, children):
        return self._boolean(children[0], False)

    def none(self, children):
        return self._create(NoneAST, start=children[0])

    def while_stmt(self, children):
        cond, body = children
        return self._create(
            WhileAST,
            cond,
            body.body[-1],
            cond=cond,
            body=body.body,
        )

    def class_name(self, children):
        return children[0]

    def _name_to_identifier(self, token):
        return self._create(
            IdentifierAST,
            token,
            name=str(token),
        )

    def class_def(self, children):
        name, body = children
        return self._create(
            ClassAST,
            start=name,
            end=body.body[-1],
            name=self._name_to_identifier(name),
            body=body.body,
            decorators=None,
        )

    def function_def(self, children):
        return_type = None
        name = None
        args = []
        body = []

        for child in children:
            if isinstance(child, FuncArgs):
                args = child.values
            elif isinstance(child, IdentifierAST):
                name = child
            elif isinstance(child, TypeAST):
                return_type = child
            elif isinstance(child, Body):
                body = child.body

        args = self._create_func_param(args)

        if name is None:
            raise NidavellirSyntaxError(
                "Function name is missing",
                self._get_line(children[0]),
            )

        if not body:
            raise NidavellirSyntaxError(
                "Function body is missing",
                self._get_line(children[0]),
            )

        globals = []
        clean_body = []
        for node in body:
            if isinstance(node, GlobalAccessAST):
                globals.append(node)
            else:
                clean_body.append(node)

        return self._create(
            FunctionAST,
            start=return_type or name,
            end=body[-1],
            name=name,
            body=clean_body,
            args=args,
            type=return_type,
            globals=globals,
        )

    def attr_access(self, children):
        return self._create(
            FieldAccessAST,
            children[0],
            children[1],
            target=children[0],
            access=children[1],
        )

    def pass_stmt(self, children):
        return self._create(PassAST, start=children[0])

    def var_decl_name(self, children):
        name = children[0]
        return self._create(
            IdentifierAST,
            name,
            name=str(name),
        )

    def declaration(self, children):
        type, name = children
        return self._create(
            StorageDeclarationAST,
            type,
            name,
            type=type,
            target=name,
        )

    def assignment_suffix(self, children):
        return children[1]

    def assignment(self, children):
        if len(children) == 2:
            target, value = children
            type = None
        elif len(children) == 3:
            type, target, value = children
        else:
            line = self._get_line(children[0]) if children else None
            raise NidavellirSyntaxError(
                f"Invalid assignment structure: expected 2 or 3 children, got {len(children)}",
                line,
            )

        return self._create(
            AssignAST,
            target,
            value,
            target=target,
            value=value,
            type=type,
        )
