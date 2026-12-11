"""Unit tests for failure-mode classification on realistic pytest output."""

import pytest

from agent_eval.classify import classify_failure
from agent_eval.models import FailureMode

ASSERTION_TRACE = """
solution.py:10: in scale
    return [v * factor for v in values]
E   assert [2, 4, 6] == [2, 4, 7]
"""

PLAIN_ASSERT_TRACE = """
test_hidden.py:42: in test_edge_boundary
    assert limiter.allow("u", 100.0) is False
E   assert True is False
"""

CRASH_TRACE = """
solution.py:3: in scale
    first = values[0]
E   IndexError: list index out of range
"""

MISSING_ATTR_TRACE = """
test_hidden.py:5: in test_basic_multiplies_each_element
    solution.scale([1, 2, 3], 2)
E   AttributeError: module 'solution' has no attribute 'scale'
"""

IMPORT_ERROR_TRACE = """
E   ImportError: cannot import name 'RateLimiter' from 'solution' (solution.py)
"""

DEEP_ATTRIBUTE_ERROR = """
solution.py:12: in scale
    return factor.real
E   AttributeError: 'int' object has no attribute 'real'
"""

TYPE_ERROR_TRACE = """
solution.py:7: in allow
    count += timestamps[user]
E   TypeError: unsupported format string passed to list.__format__
"""

MULTILINE_MESSAGE_TRACE = """
solution.py:9: in scale
    raise ValueError("factor out of range:\\nexpected 0 < f <= 100")
E   ValueError: factor out of range:
E   expected 0 < f <= 100
"""

QUALIFIED_EXCEPTION_TRACE = """
solution.py:15: in allow
    raise InvalidInputError("empty user id")
E   solution.InvalidInputError: empty user id
"""


@pytest.mark.parametrize(
    "text, mode, exc",
    [
        (ASSERTION_TRACE, FailureMode.WRONG_OUTPUT, None),
        (PLAIN_ASSERT_TRACE, FailureMode.WRONG_OUTPUT, None),
        (CRASH_TRACE, FailureMode.CRASH, "IndexError"),
        (MISSING_ATTR_TRACE, FailureMode.MISSING_IMPLEMENTATION, "AttributeError"),
        (IMPORT_ERROR_TRACE, FailureMode.MISSING_IMPLEMENTATION, "ImportError"),
        (DEEP_ATTRIBUTE_ERROR, FailureMode.CRASH, "AttributeError"),
        (TYPE_ERROR_TRACE, FailureMode.CRASH, "TypeError"),
        (MULTILINE_MESSAGE_TRACE, FailureMode.CRASH, "ValueError"),
        (QUALIFIED_EXCEPTION_TRACE, FailureMode.CRASH, "solution.InvalidInputError"),
        ("", FailureMode.WRONG_OUTPUT, None),
        ("assert 1 == 2", FailureMode.WRONG_OUTPUT, None),
    ],
)
def test_classify(text, mode, exc):
    assert classify_failure(text) == (mode, exc)
