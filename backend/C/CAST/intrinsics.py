from language.types import BooleanType, StringType

from .nodes import CBool, CCall, CGroup, CIdentifier, CString


class IntrinsicTransformer:
    headers = {
        "print": ("print.h",),
        "input": ("input.h",),
        "ord": ("Nida_str.h",),
    }

    def print(self, args):
        if not args:
            return CGroup(
                body=(
                    CCall(
                        callee=CIdentifier(name="printf"),
                        args=(CString(value="\n", type=StringType()),),
                    ),
                )
            )

        calls = []

        for index in range(0, len(args), 4):
            chunk = args[index : index + 4]
            is_last = index + 4 >= len(args)

            if is_last:
                calls.append(
                    CCall(
                        callee=CIdentifier(name=f"Nida_print_a{len(chunk)}"),
                        args=tuple(chunk),
                    )
                )
            else:
                calls.append(
                    CCall(
                        callee=CIdentifier(name=f"_Nida_print_a{len(chunk)}"),
                        args=tuple(chunk) + (CBool(value=False, type=BooleanType()),),
                    )
                )

        return CGroup(body=tuple(calls))

    def input(self, args):
        return CCall(callee=CIdentifier(name="Nida_input"), args=tuple(args))

    def ord(self, args):
        return CCall(callee=CIdentifier(name="Nida_str_ord0"), args=tuple(args))
