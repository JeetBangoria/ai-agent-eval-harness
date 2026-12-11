"""Tests for rubric scoring math."""

from pathlib import Path

import pytest

from agent_eval.models import FailureMode, TaskRun, TestOutcome, Tier
from agent_eval.runner import missing_submission_run
from agent_eval.scoring import overall_score, score_task
from agent_eval.tasks import load_task

FIXTURES = Path(__file__).parent / "fixtures"
TASK = load_task(FIXTURES / "tasks" / "toy_scale")  # weights: basic .5 / edge .3 / stress .2


def make_run(results: list[TestOutcome], **kwargs) -> TaskRun:
    return TaskRun(task=TASK, candidate="c", results=results, wall_time=1.0, **kwargs)


def passed(tier: Tier) -> TestOutcome:
    return TestOutcome(node_id=f"hidden_tests.py::test_{tier.value}_x", tier=tier, outcome="passed", duration=0.1)


def failed(tier: Tier, mode: FailureMode = FailureMode.WRONG_OUTPUT) -> TestOutcome:
    return TestOutcome(
        node_id=f"hidden_tests.py::test_{tier.value}_y",
        tier=tier,
        outcome="failed",
        duration=0.1,
        failure_mode=mode,
    )


def test_perfect_score():
    run = make_run([passed(Tier.BASIC), passed(Tier.EDGE), passed(Tier.STRESS)])
    assert score_task(run).score == 100.0


def test_weighted_partial_score():
    # basic 1/1, edge 1/2, stress 0/1 -> 100*(0.5*1 + 0.3*0.5 + 0.2*0)/1.0 = 65
    run = make_run(
        [
            passed(Tier.BASIC),
            passed(Tier.EDGE),
            failed(Tier.EDGE),
            failed(Tier.STRESS, FailureMode.TIMEOUT),
        ]
    )
    score = score_task(run)
    assert score.score == pytest.approx(65.0)
    assert score.failure_modes == {FailureMode.WRONG_OUTPUT: 1, FailureMode.TIMEOUT: 1}


def test_empty_tier_redistributes_weight():
    # no stress tests collected: normalize over basic+edge only
    run = make_run([passed(Tier.BASIC), failed(Tier.EDGE)])
    # 100*(0.5*1 + 0.3*0)/0.8 = 62.5
    assert score_task(run).score == pytest.approx(62.5)


def test_zero_score():
    run = make_run([failed(Tier.BASIC), failed(Tier.EDGE)])
    assert score_task(run).score == 0.0


def test_setup_error_is_zero_with_import_error_mode():
    run = make_run([], setup_error="SyntaxError: invalid syntax (solution.py, line 3)")
    score = score_task(run)
    assert score.score == 0.0
    assert score.failure_modes == {FailureMode.IMPORT_ERROR: 1}


def test_missing_submission_is_zero_with_missing_mode():
    score = score_task(missing_submission_run(TASK, "ghost"))
    assert score.score == 0.0
    assert score.failure_modes == {FailureMode.MISSING_IMPLEMENTATION: 1}


def test_dominant_failure_mode():
    run = make_run([failed(Tier.EDGE), failed(Tier.EDGE), failed(Tier.BASIC, FailureMode.CRASH)])
    assert score_task(run).dominant_failure_mode is FailureMode.WRONG_OUTPUT


def test_overall_is_mean():
    run_a = make_run([passed(Tier.BASIC), passed(Tier.EDGE), passed(Tier.STRESS)])
    run_b = make_run([failed(Tier.BASIC)])
    assert overall_score([score_task(run_a), score_task(run_b)]) == pytest.approx(50.0)
    assert overall_score([]) == 0.0
