"""Core data types shared across the harness.

The pipeline is: load tasks (tasks.py) -> run a candidate against hidden
tests (runner.py) -> classify failures (classify.py) -> score with the rubric
(scoring.py) -> render a report (report.py). These types are the glue.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from pathlib import Path


class Tier(enum.Enum):
    """Test tiers, ordered by how demanding they are.

    Hidden tests declare their tier by name prefix: ``test_basic_*``,
    ``test_edge_*`` or ``test_stress_*``.
    """

    BASIC = "basic"
    EDGE = "edge"
    STRESS = "stress"

    @classmethod
    def from_test_name(cls, test_name: str) -> "Tier | None":
        """Return the tier implied by a test function name, or None."""
        for tier in cls:
            if test_name.startswith(f"test_{tier.value}_"):
                return tier
        return None


class FailureMode(enum.Enum):
    """Why a test failed, from the evaluator's point of view.

    The taxonomy is deliberately small; each mode maps to a different
    corrective action for the agent or its operator.
    """

    WRONG_OUTPUT = "wrong_output"  # assertion failed: the code ran but returned the wrong value
    CRASH = "crash"  # an exception other than an assertion escaped the implementation
    TIMEOUT = "timeout"  # the tier did not finish inside its wall-clock budget
    IMPORT_ERROR = "import_error"  # the submission cannot be imported/collected at all
    MISSING_IMPLEMENTATION = "missing_implementation"  # required function/class absent or file missing


@dataclass(frozen=True)
class Task:
    """One coding task: a prompt, hidden tiered tests and a reference solution."""

    id: str
    title: str
    path: Path
    prompt_path: Path
    reference_path: Path
    tests_path: Path
    timeout_seconds: float  # wall-clock budget per tier run
    tier_weights: dict[Tier, float]
    required_symbols: tuple[str, ...]
    summary: str = ""


@dataclass(frozen=True)
class TestOutcome:
    """Outcome of one hidden test for one candidate."""

    __test__ = False  # not a pytest test class despite the name

    node_id: str  # e.g. hidden_tests.py::test_edge_window_boundary
    tier: Tier
    outcome: str  # "passed" | "failed" | "error" | "skipped"
    duration: float  # seconds, as reported by pytest
    message: str = ""  # failure text (traceback), empty on success
    failure_mode: FailureMode | None = None
    exception_type: str | None = None  # e.g. "TypeError" for crashes


@dataclass
class TaskRun:
    """Everything the runner measured for one (candidate, task) pair."""

    task: Task
    candidate: str
    results: list[TestOutcome]
    wall_time: float
    timed_out: bool = False  # at least one tier hit its wall-clock budget
    setup_error: str | None = None  # collection/import failure: tests never ran


@dataclass(frozen=True)
class TierScore:
    tier: Tier
    passed: int
    total: int
    weight: float

    @property
    def fraction(self) -> float:
        return self.passed / self.total if self.total else 0.0


@dataclass(frozen=True)
class TaskScore:
    """Rubric score for one (candidate, task) pair, 0-100."""

    task_id: str
    candidate: str
    score: float
    tiers: tuple[TierScore, ...]
    failure_modes: dict[FailureMode, int] = field(default_factory=dict)

    @property
    def dominant_failure_mode(self) -> FailureMode | None:
        if not self.failure_modes:
            return None
        return max(self.failure_modes, key=lambda m: (self.failure_modes[m], m.value))
