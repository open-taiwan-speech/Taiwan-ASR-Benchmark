import importlib
import os
import sys

from twasr.drivers import DriverError, Transcribe


def load(spec: str) -> Transcribe:
    """Import `module:function` from the current directory or the installed environment."""
    module_name, _, function_name = spec.partition(":")
    if not module_name or not function_name:
        raise DriverError(f"--python expects module:function, got {spec!r}")
    if os.getcwd() not in sys.path:
        sys.path.insert(0, os.getcwd())
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise DriverError(f"cannot import {module_name!r}: {exc}") from exc
    function = getattr(module, function_name, None)
    if not callable(function):
        raise DriverError(f"{module_name!r} has no function {function_name!r}")
    return function
