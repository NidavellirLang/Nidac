import re

from utils.errors import NidavellirInternalError


class _TypeResolver:
    def __init__(self):
        self._str_register = {}
        self._regex_register = {}

    def get_from_str(self, source, **extra_kwargs):
        entry = self._str_register.get(source)

        if entry is None:
            return None

        type_cls, registered_defaults = entry

        kwargs = dict(registered_defaults)
        kwargs.update(extra_kwargs)

        return type_cls(**kwargs)

    def get_from_regex(self, source, **extra_kwargs):
        for (
            compiled,
            type_cls,
            arguments,
            registered_defaults,
        ) in self._regex_register.values():
            match = compiled.fullmatch(source)

            if match is None:
                continue

            groups = match.groupdict()

            kwargs = dict(registered_defaults)
            kwargs.update(
                {
                    name: (
                        converter(groups[group])
                        if callable(converter)
                        else converter[groups[group]]
                    )
                    for name, (group, converter) in arguments.items()
                }
            )
            kwargs.update(extra_kwargs)

            return type_cls(**kwargs)

        return None

    def _walk_simples(self, source, **kwargs):
        str_type = self._str_register.get(source)

        regex_type = next(
            (
                entry
                for entry in self._regex_register.values()
                if entry[0].fullmatch(source) is not None
            ),
            None,
        )

        if str_type is not None and regex_type is not None:
            raise NidavellirInternalError(
                f"Ambiguous type '{source}': " "matched multiple registration sources."
            )

        if str_type is not None:
            return self.get_from_str(source, **kwargs)

        if regex_type is not None:
            return self.get_from_regex(source, **kwargs)

        return None

    def resolve_simple_type(self, source, **kwargs):
        return self._walk_simples(source, **kwargs)

    def resolve_function_type(self, return_type, args):
        return None

    @staticmethod
    def _check_register(register, key):
        if key is None:
            raise NidavellirInternalError("No registration key provided.")

        if key in register:
            raise NidavellirInternalError(f"Type registration conflict: {key!r}")

    def from_str(self, name: str, *, type_cls, default=None):
        self._check_register(self._str_register, name)
        self._str_register[name] = (type_cls, default or {})

    def from_regex(self, regex: str, *, type_cls, arguments=None, default=None):
        self._check_register(self._regex_register, regex)
        self._regex_register[regex] = (
            re.compile(regex),
            type_cls,
            arguments or {},
            default or {},
        )


TypeResolver = _TypeResolver()
