"""Tests for report rendering (markdown + json)."""

import json
from pathlib import Path

from agent_eval.report import build_report, render_json, render_markdown
from agent_eval.runner import missing_submission_run, run_task
from agent_eval.scoring import score_task
from agent_eval.tasks import load_task

FIXTURES = Path(__file__).parent / "fixtures"
TASK = load_task(FIXTURES / "tasks" / "toy_scale")
CANDIDATES = FIXTURES / "candidates"


def build_demo_report():
    runs = [
        run_task(TASK, CANDIDATES / "perfect" / "toy_scale.py", "perfect"),
        run_task(TASK, CANDIDATES / "crashing" / "toy_scale.py", "crashing"),
        missing_submission_run(TASK, "ghost"),
    ]
    scores = [score_task(r) for r in runs]
    return build_report(runs, scores)


def test_markdown_sections():
    md = render_markdown(build_demo_report())
    assert md.startswith("# Evaluation report")
    assert "## Leaderboard" in md
    assert "## Score matrix" in md
    assert "## Failure-mode analysis" in md
    assert "perfect" in md and "crashing" in md and "ghost" in md
    # perfect ranks first, ghost last
    assert md.index("| perfect |") < md.index("| ghost |")
    # crash mode appears with its count and an example excerpt
    assert "crash — 1 test(s)" in md
    assert "IndexError" in md
    # missing submission is reported as missing implementation
    assert "missing_implementation" in md
    assert "clean sweep" in md  # perfect candidate has no failures


def test_json_roundtrip():
    payload = json.loads(render_json(build_demo_report()))
    assert payload["overall"]["perfect"] == 100.0
    assert payload["overall"]["ghost"] == 0.0
    modes = {
        r["failure_mode"]
        for run in payload["runs"]
        for r in run["results"]
        if r["failure_mode"] is not None
    }
    assert modes == {"crash"}
    ghost_run = next(r for r in payload["runs"] if r["candidate"] == "ghost")
    assert "no submission file" in ghost_run["setup_error"]


def test_tier_counts_in_matrix_section():
    md = render_markdown(build_demo_report())
    # crashing candidate: edge tier has failures; the per-task line shows fractions
    assert "edge 3/4" in md  # 4 edge tests, empty-input one crashes
