"""End-to-end runner tests using the toy fixture task."""

import time
from pathlib import Path

import pytest

from agent_eval.models import FailureMode, Tier
from agent_eval.runner import missing_submission_run, run_task
from agent_eval.tasks import load_task

FIXTURES = Path(__file__).parent / "fixtures"
TASK = load_task(FIXTURES / "tasks" / "toy_scale")
CANDIDATES = FIXTURES / "candidates"


def run(candidate: str, timeout_scale: float = 1.0):
    return run_task(TASK, CANDIDATES / candidate / "toy_scale.py", candidate, timeout_scale)


def test_perfect_submission_passes_everything():
    result = run("perfect")
    assert result.setup_error is None
    assert not result.timed_out
    assert len(result.results) == 7
    assert all(r.outcome == "passed" for r in result.results)
    assert {r.tier for r in result.results} == {Tier.BASIC, Tier.EDGE, Tier.STRESS}


def test_buggy_submission_fails_edge_tier_only():
    result = run("buggy")
    failed = [r for r in result.results if r.outcome != "passed"]
    assert [r.node_id for r in failed] == ["hidden_tests.py::test_edge_negative_factor"]
    assert failed[0].failure_mode is FailureMode.WRONG_OUTPUT
    assert failed[0].exception_type is None


def test_crashing_submission_classified_as_crash():
    result = run("crashing")
    crashed = [r for r in result.results if r.failure_mode is FailureMode.CRASH]
    assert crashed, "expected at least one crash-classified failure"
    assert all(r.exception_type == "IndexError" for r in crashed)
    # the crash happens only on the empty-input edge case; basics still pass
    assert any(r.node_id.endswith("test_basic_multiplies_each_element") and r.outcome == "passed" for r in result.results)


def test_missing_required_symbol():
    result = run("missing_symbol")
    failed = [r for r in result.results if r.outcome != "passed"]
    assert failed
    assert all(r.failure_mode is FailureMode.MISSING_IMPLEMENTATION for r in failed)
    assert all(r.exception_type == "AttributeError" for r in failed)


def test_syntax_error_surfaces_as_setup_error():
    result = run("broken_import")
    assert result.setup_error is not None
    assert result.results == []


def test_timeout_zeroes_only_the_slow_tier():
    result = run("slow", timeout_scale=0.05)  # 1.5s budget per tier; slow candidate sleeps 30s
    assert result.timed_out
    stress = [r for r in result.results if r.tier is Tier.STRESS]
    assert stress and all(r.failure_mode is FailureMode.TIMEOUT for r in stress)
    basic = [r for r in result.results if r.tier is Tier.BASIC]
    assert basic and all(r.outcome == "passed" for r in basic)


def test_timeout_run_finishes_quickly():
    started = time.monotonic()
    run("slow", timeout_scale=0.05)
    assert time.monotonic() - started < 15


def test_results_carry_durations():
    result = run("perfect")
    assert all(r.duration >= 0 for r in result.results)
    assert sum(r.duration for r in result.results) > 0


def test_missing_submission_run():
    result = missing_submission_run(TASK, "ghost")
    assert result.setup_error is not None
    assert "no submission file" in result.setup_error
