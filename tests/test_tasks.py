"""Tests for task loading and validation."""

from pathlib import Path

import pytest

from agent_eval.models import Tier
from agent_eval.tasks import TaskValidationError, load_task, load_tasks

FIXTURE_TASKS = Path(__file__).parent / "fixtures" / "tasks"


def _write_task(tmp_path: Path, name: str = "toy", meta: str | None = None) -> Path:
    task_dir = tmp_path / name
    task_dir.mkdir()
    (task_dir / "task.yaml").write_text(meta if meta is not None else f"id: {name}\ntitle: Toy\n")
    (task_dir / "prompt.md").write_text("# Toy\n")
    (task_dir / "reference.py").write_text("pass\n")
    (task_dir / "hidden_tests.py").write_text("def test_basic_ok():\n    assert True\n")
    return task_dir


def test_load_fixture_task():
    task = load_task(FIXTURE_TASKS / "toy_scale")
    assert task.id == "toy_scale"
    assert task.title == "Scale a list of numbers"
    assert task.timeout_seconds == 30
    assert task.tier_weights == {Tier.BASIC: 0.5, Tier.EDGE: 0.3, Tier.STRESS: 0.2}
    assert task.required_symbols == ("scale",)


def test_defaults_applied(tmp_path):
    task = load_task(_write_task(tmp_path))
    assert task.timeout_seconds == 60.0
    assert sum(task.tier_weights.values()) == pytest.approx(1.0)
    assert task.required_symbols == ()


def test_load_tasks_sorts_by_id(tmp_path):
    _write_task(tmp_path, "beta")
    _write_task(tmp_path, "alpha")
    assert [t.id for t in load_tasks(tmp_path)] == ["alpha", "beta"]


def test_missing_metadata_rejected(tmp_path):
    task_dir = tmp_path / "toy"
    task_dir.mkdir()
    with pytest.raises(TaskValidationError, match="missing task.yaml"):
        load_task(task_dir)


def test_missing_tests_rejected(tmp_path):
    task_dir = _write_task(tmp_path)
    (task_dir / "hidden_tests.py").unlink()
    with pytest.raises(TaskValidationError, match="missing hidden_tests.py"):
        load_task(task_dir)


def test_id_must_match_directory(tmp_path):
    task_dir = _write_task(tmp_path, "toy", meta="id: other\ntitle: Toy\n")
    with pytest.raises(TaskValidationError, match="must match the directory name"):
        load_task(task_dir)


@pytest.mark.parametrize(
    "meta, match",
    [
        ("id: toy\ntitle: Toy\ntimeout_seconds: -5\n", "timeout_seconds must be a positive finite number"),
        ("id: toy\ntitle: Toy\ntimeout_seconds: soon\n", "timeout_seconds must be a positive finite number"),
        ("id: toy\ntitle: Toy\ntier_weights: {basic: 0.5, slow: 0.5}\n", "unknown tier 'slow'"),
        ("id: toy\ntitle: Toy\ntier_weights: {basic: -1}\n", "must be a positive finite number"),
        ("id: toy\ntitle: Toy\ntier_weights: {}\n", "non-empty mapping"),
        ("id: toy\ntitle: Toy\nrequired_symbols: scale\n", "must be a list"),
        ("id: toy\n", "title must be a non-empty string"),
    ],
)
def test_invalid_metadata_rejected(tmp_path, meta, match):
    with pytest.raises(TaskValidationError, match=match):
        load_task(_write_task(tmp_path, meta=meta))


def test_invalid_date_metadata_rejected(tmp_path):
    meta = "id: toy\ntitle: Toy\ncreated: 2024-13-45\n"
    with pytest.raises(TaskValidationError, match="could not parse task.yaml"):
        load_task(_write_task(tmp_path, meta=meta))


def test_undecodable_metadata_rejected(tmp_path):
    task_dir = _write_task(tmp_path)
    (task_dir / "task.yaml").write_bytes(b"id: toy\ntitle: \xff\xfe\n")
    with pytest.raises(TaskValidationError, match="could not parse task.yaml"):
        load_task(task_dir)


@pytest.mark.parametrize("value", [".inf", "-.inf", ".nan"])
def test_non_finite_timeout_rejected(tmp_path, value):
    meta = f"id: toy\ntitle: Toy\ntimeout_seconds: {value}\n"
    with pytest.raises(TaskValidationError, match="positive finite number"):
        load_task(_write_task(tmp_path, meta=meta))


@pytest.mark.parametrize("value", [".inf", ".nan"])
def test_non_finite_tier_weight_rejected(tmp_path, value):
    meta = f"id: toy\ntitle: Toy\ntier_weights: {{basic: {value}}}\n"
    with pytest.raises(TaskValidationError, match="positive finite number"):
        load_task(_write_task(tmp_path, meta=meta))


def test_duplicate_metadata_keys_rejected(tmp_path):
    meta = "id: toy\ntitle: Toy\ntier_weights:\n  basic: 0.5\n  basic: 0.9\n"
    with pytest.raises(TaskValidationError, match="duplicate key"):
        load_task(_write_task(tmp_path, meta=meta))


def test_merge_keys_in_metadata_load(tmp_path):
    meta = (
        "id: toy\ntitle: Toy\n"
        "defaults: &d\n  basic: 0.5\n"
        "tier_weights:\n  <<: *d\n  edge: 0.3\n"
    )
    task = load_task(_write_task(tmp_path, meta=meta))
    assert task.tier_weights == {Tier.BASIC: 0.5, Tier.EDGE: 0.3}


def test_repeated_merge_keys_rejected(tmp_path):
    meta = (
        "id: toy\ntitle: Toy\n"
        "a: &a\n  basic: 0.5\n"
        "b: &b\n  basic: 0.9\n"
        "tier_weights:\n  <<: *a\n  <<: *b\n"
    )
    with pytest.raises(TaskValidationError, match="duplicate key"):
        load_task(_write_task(tmp_path, meta=meta))


def test_mistagged_metadata_rejected(tmp_path):
    meta = "id: toy\ntitle: Toy\ntier_weights: !!map [basic, 0.5]\n"
    with pytest.raises(TaskValidationError, match="not valid YAML"):
        load_task(_write_task(tmp_path, meta=meta))


def test_utf8_metadata_loads(tmp_path):
    task = load_task(_write_task(tmp_path, meta="id: toy\ntitle: Łódź\n"))
    assert task.title == "Łódź"


def test_empty_tasks_dir_rejected(tmp_path):
    with pytest.raises(TaskValidationError, match="no tasks found"):
        load_tasks(tmp_path)


def test_missing_tasks_dir_rejected(tmp_path):
    with pytest.raises(TaskValidationError, match="does not exist"):
        load_tasks(tmp_path / "nope")
