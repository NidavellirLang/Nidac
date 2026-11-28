from .sys_args_parser import SysArgs
import builtins
import sys

if SysArgs.print_log_source:

    _original_print = builtins.print

    def traced_print(*args, **kwargs):
        frame = sys._getframe(1)

        filename = frame.f_code.co_filename
        lineno = frame.f_lineno

        _original_print(f"[{filename}:{lineno}]", *args, **kwargs)

    builtins.print = traced_print
