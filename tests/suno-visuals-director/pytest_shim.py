"""The few pytest helpers these suites use, on plain unittest.

The module's runner (`uv run dev-tools/run-tests.py`) runs every suite with
unittest and no pytest. Test files import this as `pytest` and end with
`as_unittest(globals(), "<ClassName>")`, which turns each `test_*` function
into a TestCase method, handing it `tmp_path` and `monkeypatch` when it asks.
"""

from __future__ import annotations

import contextlib
import importlib
import inspect
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock


class MonkeyPatch:
    """setenv / delenv / setattr, undone at cleanup."""

    def __init__(self) -> None:
        self._env = mock.patch.dict(os.environ)
        self._env.start()
        self._attrs: list[tuple[object, str, object]] = []

    def setenv(self, name: str, value: str) -> None:
        os.environ[name] = value

    def delenv(self, name: str, raising: bool = True) -> None:
        if raising and name not in os.environ:
            raise KeyError(name)
        os.environ.pop(name, None)

    def setattr(self, target: object, name: str, value: object) -> None:
        self._attrs.append((target, name, getattr(target, name)))
        setattr(target, name, value)

    def undo(self) -> None:
        for target, name, old in reversed(self._attrs):
            setattr(target, name, old)
        self._env.stop()


@contextlib.contextmanager
def raises(exc_type: type[BaseException], match: str | None = None):
    try:
        yield
    except exc_type as exc:
        if match is not None and not re.search(match, str(exc)):
            raise AssertionError(f"{exc!r} does not match {match!r}") from exc
    else:
        raise AssertionError(f"{exc_type.__name__} not raised")


def importorskip(name: str):
    try:
        return importlib.import_module(name)
    except ImportError as exc:
        raise unittest.SkipTest(f"{name} not installed") from exc


def as_unittest(namespace: dict, class_name: str) -> None:
    """Move every module-level test_* function into a TestCase named class_name."""
    case = type(class_name, (unittest.TestCase,), {})

    def wrap(func):
        def method(self: unittest.TestCase) -> None:
            params = inspect.signature(func).parameters
            kwargs = {}
            if "tmp_path" in params:
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                kwargs["tmp_path"] = Path(tmp.name)
            if "monkeypatch" in params:
                patcher = MonkeyPatch()
                self.addCleanup(patcher.undo)
                kwargs["monkeypatch"] = patcher
            func(**kwargs)

        method.__name__ = func.__name__
        return method

    for name, func in list(namespace.items()):
        if name.startswith("test_") and inspect.isfunction(func):
            setattr(case, name, wrap(func))
            del namespace[name]
    namespace[class_name] = case
