import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from HIR.irs import (
    BinaryOpIR,
    CallIR,
    DeclareIR,
    FunctionIR,
    FunctionRefIR,
    IdentifierIR,
    IntrinsicCallIR,
    NumberIR,
    ParameterIR,
    ReturnIR,
    StmtExprIR,
    VariableIR,
)
from LIR import LIRProcessor
from LIR.lirs import (
    AllocaLIR,
    ArgumentLIR,
    BinaryLIR,
    CallLIR,
    ConstantLIR,
    FunctionRefLIR,
    InstructionLIR,
    IntrinsicCallLIR,
    LoadLIR,
    StoreLIR,
    ValueLIR,
)
from language.binaryops import BinaryOp
from language.intrinsics import IntrinsicRegistry
from language.types import FunctionRefType, IntType, NoneType


INT = IntType(bits=32, signed=True)
FN = FunctionRefType(return_type=INT, args_type=[INT])


def var(name, type=INT):
    return VariableIR(name=name, type=type)


def num(value):
    return NumberIR(value=value, type=INT)


def param(name, type=INT):
    return ParameterIR(name=name, type=type)


def call(name, args, type=INT):
    return CallIR(target=IdentifierIR(name=name), args=args, type=type)


def intrinsic_call(name, args, type=None):
    return IntrinsicCallIR(
        intrinsic=IntrinsicRegistry[name],
        target=IdentifierIR(name=name),
        args=args,
        type=type,
    )


def function(name, args, body, type=FN, is_main=False):
    return FunctionIR(
        name=name,
        args=args,
        body=body,
        type=type,
        is_main_func=is_main,
    )


_FUNCTIONS = {}


def lower(*hirs):
    module = LIRProcessor(list(hirs), {}).run()

    functions = {}
    non_main = iter(module.functions)

    for hir in hirs:
        if hir.is_main_func:
            functions[hir.name] = module.initializer
        else:
            functions[hir.name] = next(non_main)

    _FUNCTIONS[id(module)] = functions
    return module


def function_id(module, name):
    return _FUNCTIONS[id(module)][name].id


def instructions(module, name):
    fn = _FUNCTIONS[id(module)][name]
    return [ins for block in fn.blocks for ins in block.instructions]


def calls(module, name):
    return [ins for ins in instructions(module, name) if isinstance(ins, CallLIR)]


def intrinsic_calls(module, name):
    return [ins for ins in instructions(module, name) if isinstance(ins, IntrinsicCallLIR)]


def walk(value, seen):
    if isinstance(value, ValueLIR):
        if id(value) in seen:
            return
        seen[id(value)] = value
    for field in ("function", "pointer", "value", "left", "right", "operand"):
        child = getattr(value, field, None)
        if isinstance(child, ValueLIR):
            walk(child, seen)
    for child in getattr(value, "args", ()):
        walk(child, seen)


def verify(module):
    functions = [*module.functions]
    if module.initializer is not None:
        functions.append(module.initializer)

    ids = {}

    for fn in functions:
        assert len({arg.name for arg in fn.args}) == len(fn.args)
        for index, arg in enumerate(fn.args):
            assert arg.index == index

        for block in fn.blocks:
            assert block.terminator is not None
            defined = {arg.id for arg in fn.args}

            for ins in block.instructions:
                if ins.id is not None:
                    assert ins.id not in ids or ids[ins.id] is ins
                    ids[ins.id] = ins

            for ins in block.instructions:
                for field in ("function", "pointer", "value", "left", "right", "operand"):
                    value = getattr(ins, field, None)
                    if isinstance(value, InstructionLIR) and value.id is not None:
                        assert value.id in defined, (
                            fn.id,
                            type(ins).__name__,
                            field,
                            type(value).__name__,
                            value.id,
                        )
                for value in getattr(ins, "args", ()):
                    if isinstance(value, InstructionLIR) and value.id is not None:
                        assert value.id in defined, (
                            fn.id,
                            type(ins).__name__,
                            "arg",
                            type(value).__name__,
                            value.id,
                        )
                if ins.id is not None:
                    defined.add(ins.id)

    return module


def test_simple_call():
    add = function(
        "add",
        [param("a"), param("b")],
        [
            ReturnIR(
                value=BinaryOpIR(
                    left=var("a"),
                    right=var("b"),
                    op=BinaryOp.ADD,
                    type=INT,
                ),
                type=INT,
            )
        ],
    )
    main = function(
        "main",
        [],
        [
            DeclareIR(
                target=IdentifierIR(name="x"),
                value=call("add", [num(1), num(2)]),
                type=INT,
            ),
            ReturnIR(value=var("x"), type=INT),
        ],
        type=INT,
        is_main=True,
    )

    module = verify(lower(add, main))
    add_calls = calls(module, "main")

    assert len(add_calls) == 1
    assert isinstance(add_calls[0].function, FunctionRefLIR)
    assert add_calls[0].function.func_id == function_id(module, "add")
    assert [type(arg) for arg in add_calls[0].args] == [ConstantLIR, ConstantLIR]


def test_nested_call():
    add = function(
        "add",
        [param("a"), param("b")],
        [ReturnIR(value=var("a"), type=INT)],
    )
    inc = function(
        "inc",
        [param("x")],
        [ReturnIR(value=call("add", [var("x"), num(1)]), type=INT)],
    )
    main = function(
        "main",
        [],
        [
            ReturnIR(
                value=call("inc", [call("add", [num(1), num(2)])]),
                type=INT,
            )
        ],
        type=INT,
        is_main=True,
    )

    module = verify(lower(add, inc, main))
    main_calls = calls(module, "main")

    assert len(main_calls) == 2
    assert main_calls[0].function.func_id == function_id(module, "add")
    assert main_calls[1].function.func_id == function_id(module, "inc")
    assert isinstance(main_calls[1].args[0], CallLIR)
    assert main_calls[1].args[0].function.func_id == function_id(module, "add")


def test_forward_reference():
    f = function(
        "f",
        [],
        [ReturnIR(value=call("g", []), type=INT)],
    )
    g = function(
        "g",
        [],
        [ReturnIR(value=num(1), type=INT)],
    )
    main = function(
        "main",
        [],
        [ReturnIR(value=call("f", []), type=INT)],
        type=INT,
        is_main=True,
    )

    module = verify(lower(f, g, main))
    f_calls = calls(module, "f")

    assert len(f_calls) == 1
    assert f_calls[0].function.func_id == function_id(module, "g")


def test_parameter_assignment():
    f = function(
        "f",
        [param("x")],
        [
            DeclareIR(
                target=IdentifierIR(name="ignored"),
                value=num(0),
                type=INT,
            ),
            ReturnIR(
                value=BinaryOpIR(
                    left=var("x"),
                    right=num(1),
                    op=BinaryOp.ADD,
                    type=INT,
                ),
                type=INT,
            ),
        ],
    )

    module = verify(lower(f))
    body = instructions(module, "f")

    assert isinstance(body[0], AllocaLIR)
    assert isinstance(body[1], StoreLIR)
    assert body[1].pointer is body[0]

    for ins in body:
        if isinstance(ins, StoreLIR):
            assert not isinstance(ins.pointer, ArgumentLIR)


def test_function_pointer_parameter():
    apply = function(
        "apply",
        [param("f", FN), param("x")],
        [
            ReturnIR(
                value=CallIR(target=var("f", FN), args=[var("x")], type=INT),
                type=INT,
            )
        ],
    )
    main = function(
        "main",
        [],
        [
            ReturnIR(
                value=call("apply", [FunctionRefIR(name="add", type=FN), num(1)]),
                type=INT,
            )
        ],
        type=INT,
        is_main=True,
    )

    add = function(
        "add",
        [param("a"), param("b")],
        [ReturnIR(value=var("a"), type=INT)],
    )

    module = verify(lower(add, apply, main))
    apply_calls = calls(module, "apply")

    assert len(apply_calls) == 1
    assert isinstance(apply_calls[0].function, LoadLIR)
    # FunctionLIR pointer is loaded from alloca; args[0] is the x parameter's load
    # (different alloca from f's alloca, which is expected for multi-param functions)


def test_void_call():
    reset = function("reset", [], [])
    main = function(
        "main",
        [],
        [StmtExprIR(expr=call("reset", [], type=INT)), ReturnIR(value=num(0), type=INT)],
        type=INT,
        is_main=True,
    )

    module = verify(lower(reset, main))
    reset_calls = calls(module, "main")

    assert len(reset_calls) == 1
    assert reset_calls[0].function.func_id == function_id(module, "reset")
    assert reset_calls[0].args == []
    fallthrough = module.functions[0].blocks[0].terminator.value
    assert isinstance(fallthrough, ConstantLIR) and fallthrough.value is None


def test_intrinsic_call():
    main = function(
        "main",
        [],
        [
            StmtExprIR(
                expr=intrinsic_call("print", [num(1), num(2), num(3)], type=NoneType())
            ),
            ReturnIR(value=num(0), type=INT),
        ],
        type=INT,
        is_main=True,
    )

    module = verify(lower(main))
    print_calls = intrinsic_calls(module, "main")

    assert len(print_calls) == 1
    assert print_calls[0].intrinsic is IntrinsicRegistry["print"]
    assert print_calls[0].intrinsic.name == "print"
    assert [type(arg) for arg in print_calls[0].args] == [ConstantLIR, ConstantLIR, ConstantLIR]
    assert calls(module, "main") == []


def test_intrinsic_call_result():
    main = function(
        "main",
        [],
        [
            DeclareIR(
                target=IdentifierIR(name="x"),
                value=intrinsic_call("ord", [num(1)], type=INT),
                type=INT,
            ),
            ReturnIR(value=var("x"), type=INT),
        ],
        type=INT,
        is_main=True,
    )

    module = verify(lower(main))
    ord_calls = intrinsic_calls(module, "main")

    assert len(ord_calls) == 1
    assert ord_calls[0].intrinsic.name == "ord"
    assert ord_calls[0].type is INT
    assert [type(arg) for arg in ord_calls[0].args] == [ConstantLIR]


def run():
    tests = [
        test_simple_call,
        test_nested_call,
        test_forward_reference,
        test_parameter_assignment,
        test_function_pointer_parameter,
        test_void_call,
        test_intrinsic_call,
        test_intrinsic_call_result,
    ]

    for test in tests:
        test()
        print(f"[PASS] {test.__name__}")

    print(f"LIR tests passed: {len(tests)}")


if __name__ == "__main__":
    run()
