"""End-to-end CLI tests on the toy fixtures."""

import json
import shutil
from pathlib import Path

import pytest

from agent_eval.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def workspace(tmp_path):
    tasks = tmp_path / "tasks"
    candidates = tmp_path / "candidates"
    shutil.copytree(FIXTURES / "tasks", tasks)
    # keep the suite fast: drop the intentionally-slow candidate except where needed
    shutil.copytree(FIXTURES / "candidates", candidates)
    shutil.rmtree(candidates / "slow")
    return tmp_path


def test_validate_passes_on_fixture_tasks(workspace):
    assert main(["validate", "--tasks-dir", str(workspace / "tasks")]) == 0


def test_validate_fails_when_reference_is_wrong(workspace):
    reference = workspace / "tasks" / "toy_scale" / "reference.py"
    reference.write_text("def scale(values, factor):\n    return [v * factor + 1 for v in values]\n")
    assert main(["validate", "--tasks-dir", str(workspace / "tasks")]) == 1


def test_validate_catches_failure_masked_by_score_rounding(workspace, monkeypatch):
    # a failure costing less than 0.05 points rounds to a perfect 100.0;
    # validate must judge the outcomes, not the rounded score
    reference = workspace / "tasks" / "toy_scale" / "reference.py"
    reference.write_text("def scale(values, factor):\n    return [v * factor + 1 for v in values]\n")
    import dataclasses

    import agent_eval.cli as cli

    real_score_task = cli.score_task

    def inflated_score(run):
        return dataclasses.replace(real_score_task(run), score=100.0)

    monkeypatch.setattr(cli, "score_task", inflated_score)
    assert main(["validate", "--tasks-dir", str(workspace / "tasks")]) == 1


def test_validate_fails_when_tested_tiers_carry_no_weight(workspace):
    tests = workspace / "tasks" / "toy_scale" / "hidden_tests.py"
    tests.write_text(
        "import solution\n\n"
        "def test_edge_empty_input():\n"
        "    assert solution.scale([], 5) == []\n"
    )
    meta = workspace / "tasks" / "toy_scale" / "task.yaml"
    meta.write_text(meta.read_text().replace("  edge: 0.3\n", "").replace("  stress: 0.2\n", ""))
    assert main(["validate", "--tasks-dir", str(workspace / "tasks")]) == 1


def test_validate_reports_untiered_tests(workspace, capsys):
    tests = workspace / "tasks" / "toy_scale" / "hidden_tests.py"
    tests.write_text(tests.read_text() + "\n\ndef test_helper_untiered():\n    assert True\n")
    assert main(["validate", "--tasks-dir", str(workspace / "tasks")]) == 1
    assert "tier naming convention" in capsys.readouterr().out


def test_run_writes_report(workspace, capsys):
    out = workspace / "results"
    code = main(
        [
            "run",
            "--tasks-dir",
            str(workspace / "tasks"),
            "--candidates-dir",
            str(workspace / "candidates"),
            "--out",
            str(out),
        ]
    )
    assert code == 0
    assert (out / "report.md").is_file()
    payload = json.loads((out / "report.json").read_text())
    assert payload["overall"]["perfect"] == 100.0
    assert payload["overall"]["buggy"] < 100.0
    stdout = capsys.readouterr().out
    assert "perfect × toy_scale: 100.0" in stdout


def test_run_rejects_missing_candidates_dir(workspace, capsys):
    code = main(
        [
            "run",
            "--tasks-dir",
            str(workspace / "tasks"),
            "--candidates-dir",
            str(workspace / "nope"),
        ]
    )
    assert code == 2
    assert "does not exist" in capsys.readouterr().err


def test_list(workspace, capsys):
    assert main(["list", "--tasks-dir", str(workspace / "tasks")]) == 0
    assert "toy_scale" in capsys.readouterr().out


def test_invalid_tasks_dir_errors_cleanly(workspace, capsys):
    code = main(["validate", "--tasks-dir", str(workspace / "empty")])
    assert code == 2
    assert "error:" in capsys.readouterr().err
