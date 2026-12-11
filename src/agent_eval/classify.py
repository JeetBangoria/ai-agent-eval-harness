"""Classify a failing test into a failure mode.

pytest puts the captured traceback in the junit ``<failure>`` text, with the
exception line prefixed by ``E``. The last such line carries the exception
that escaped, which is what distinguishes the modes:

- ``assert ...`` / ``AssertionError``        -> WRONG_OUTPUT (ran fine, wrong value)
- ``AttributeError: module 'solution' ...``  -> MISSING_IMPLEMENTATION (required symbol absent)
- ``ImportError: cannot import name ...``    -> MISSING_IMPLEMENTATION
- any other exception type                   -> CRASH (unhandled exception)
"""

from __future__ import annotations

import re

from .models import FailureMode

_E_LINE = re.compile(r"^E\s+(.+?)\s*$", re.MULTILINE)
# Exception type at line start, optionally qualified by a (lowercase) module
# path — pytest renders custom exceptions as e.g. `solution.InvalidInputError`.
_EXCEPTION = re.compile(r"^((?:[a-z_]\w*\.)*[A-Z]\w*)(?::|\s|$)")
_MISSING_MODULE_ATTR = re.compile(r"module 'solution' has no attribute")
_IMPORT_NAME = re.compile(r"(ImportError: cannot import name|cannot import name .* from 'solution')")

_KNOWN_NON_ERROR_EXCEPTIONS = {
    "StopIteration",
    "StopAsyncIteration",
    "KeyboardInterrupt",
    "SystemExit",
    "GeneratorExit",
}


def classify_failure(message: str) -> tuple[FailureMode, str | None]:
    """Return (failure mode, exception type if any) for a pytest failure text."""
    e_lines = _E_LINE.findall(message)
    if not e_lines:
        # No parseable traceback: pytest also uses the failure node's message
        # attribute, which holds the exception's first line.
        first = message.strip().splitlines()[0] if message.strip() else ""
        if first.startswith("assert") or first.startswith("AssertionError"):
            return FailureMode.WRONG_OUTPUT, None
        match = _EXCEPTION.match(first)
        if match and match.group(1) != "E":
            return _classify_exception(match.group(1), first)
        return FailureMode.WRONG_OUTPUT, None

    # A multiline exception message pads the traceback with continuation
    # lines after the header, so scan backwards for the first classifiable
    # line rather than trusting the last one.
    for line in reversed(e_lines):
        if line.startswith("assert") or line.startswith("AssertionError"):
            return FailureMode.WRONG_OUTPUT, None
        match = _EXCEPTION.match(line)
        if match:
            return _classify_exception(match.group(1), line)
    return FailureMode.WRONG_OUTPUT, None


def _classify_exception(exc_type: str, line: str) -> tuple[FailureMode, str | None]:
    if _MISSING_MODULE_ATTR.search(line) or _IMPORT_NAME.search(line):
        return FailureMode.MISSING_IMPLEMENTATION, exc_type
    if exc_type.endswith(("Error", "Exception")) or exc_type in _KNOWN_NON_ERROR_EXCEPTIONS:
        return FailureMode.CRASH, exc_type
    return FailureMode.WRONG_OUTPUT, None
