"""Loading and validating task definitions.

A task is a directory under the tasks root::

    tasks/sliding_window_rate_limiter/
        task.yaml        metadata: title, timeout, rubric weights, required symbols
        prompt.md        the spec an evaluated agent would receive
        reference.py     a solution that must score 100 (validated by `agent-eval validate`)
        hidden_tests.py  pytest tests, tiered by name: test_basic_*, test_edge_*, test_stress_*

Hidden tests import the candidate code as the module ``solution``; the runner
copies the candidate file into the sandbox under that name.
"""

from __future__ import annotations

import math
from pathlib import Path

import yaml

from .models import Task, Tier

TASK_METADATA = "task.yaml"
PROMPT_FILE = "prompt.md"
REFERENCE_FILE = "reference.py"
TESTS_FILE = "hidden_tests.py"

DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_TIER_WEIGHTS = {Tier.BASIC: 0.5, Tier.EDGE: 0.35, Tier.STRESS: 0.15}


class TaskValidationError(ValueError):
    """A task directory is malformed or internally inconsistent."""


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys.

    Plain safe_load silently keeps the last value of a repeated key, which
    would hide a misconfigured tier weight.
    """

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            seen: set = set()
            for key_node, _ in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    # merge resolution stays with the base constructor, but a
                    # repeated << would silently shadow the earlier merge
                    key = "tag:yaml.org,2002:merge"
                else:
                    key = self.construct_object(key_node, deep=True)
                try:
                    if key in seen:
                        raise yaml.constructor.ConstructorError(
                            "while constructing a mapping",
                            node.start_mark,
                            f"found duplicate key {key!r}",
                            key_node.start_mark,
                        )
                    seen.add(key)
                except TypeError:  # unhashable key: the base constructor reports it
                    pass
        return super().construct_mapping(node, deep=deep)


def _fail(task_dir: Path, reason: str) -> TaskValidationError:
    return TaskValidationError(f"{task_dir.name}: {reason}")


def load_task(task_dir: Path) -> Task:
    """Load one task directory, raising TaskValidationError if malformed."""
    meta_path = task_dir / TASK_METADATA
    if not meta_path.is_file():
        raise _fail(task_dir, f"missing {TASK_METADATA}")

    try:
        meta = yaml.load(meta_path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
    except yaml.YAMLError as exc:
        raise _fail(task_dir, f"{TASK_METADATA} is not valid YAML: {exc}") from exc
    except ValueError as exc:
        raise _fail(task_dir, f"could not parse {TASK_METADATA}: {exc}") from exc
    if not isinstance(meta, dict):
        raise _fail(task_dir, f"{TASK_METADATA} must be a mapping")

    for filename in (PROMPT_FILE, REFERENCE_FILE, TESTS_FILE):
        if not (task_dir / filename).is_file():
            raise _fail(task_dir, f"missing {filename}")

    task_id = meta.get("id", task_dir.name)
    if not isinstance(task_id, str) or not task_id.strip():
        raise _fail(task_dir, "id must be a non-empty string")
    if task_id != task_dir.name:
        raise _fail(task_dir, f"id {task_id!r} must match the directory name")

    title = meta.get("title")
    if not isinstance(title, str) or not title.strip():
        raise _fail(task_dir, "title must be a non-empty string")

    timeout = meta.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)
    if (
        not isinstance(timeout, (int, float))
        or isinstance(timeout, bool)
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise _fail(task_dir, "timeout_seconds must be a positive finite number")

    raw_weights = meta.get("tier_weights")
    tier_weights = dict(DEFAULT_TIER_WEIGHTS)
    if raw_weights is not None:
        if not isinstance(raw_weights, dict) or not raw_weights:
            raise _fail(task_dir, "tier_weights must be a non-empty mapping")
        tier_weights = {}
        for key, weight in raw_weights.items():
            try:
                tier = Tier(key)
            except ValueError:
                valid = ", ".join(t.value for t in Tier)
                raise _fail(task_dir, f"unknown tier {key!r} in tier_weights (valid: {valid})") from None
            if (
                not isinstance(weight, (int, float))
                or isinstance(weight, bool)
                or not math.isfinite(weight)
                or weight <= 0
            ):
                raise _fail(task_dir, f"tier weight for {key!r} must be a positive finite number")
            tier_weights[tier] = float(weight)

    symbols = meta.get("required_symbols", [])
    if not isinstance(symbols, list) or not all(isinstance(s, str) and s for s in symbols):
        raise _fail(task_dir, "required_symbols must be a list of non-empty strings")

    summary = meta.get("summary", "")
    if not isinstance(summary, str):
        raise _fail(task_dir, "summary must be a string")

    return Task(
        id=task_id,
        title=title.strip(),
        path=task_dir,
        prompt_path=task_dir / PROMPT_FILE,
        reference_path=task_dir / REFERENCE_FILE,
        tests_path=task_dir / TESTS_FILE,
        timeout_seconds=float(timeout),
        tier_weights=tier_weights,
        required_symbols=tuple(symbols),
        summary=summary.strip(),
    )


def load_tasks(tasks_dir: Path) -> list[Task]:
    """Load every task under a directory, sorted by task id."""
    if not tasks_dir.is_dir():
        raise TaskValidationError(f"tasks directory {tasks_dir} does not exist")
    tasks = [load_task(d) for d in sorted(tasks_dir.iterdir()) if d.is_dir()]
    if not tasks:
        raise TaskValidationError(f"no tasks found under {tasks_dir}")
    ids = [t.id for t in tasks]
    if len(ids) != len(set(ids)):
        raise TaskValidationError(f"duplicate task ids under {tasks_dir}: {sorted(ids)}")
    return tasks
