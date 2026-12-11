"""Command-line interface.

    agent-eval run --tasks-dir tasks --candidates-dir examples/candidates --out results/
    agent-eval validate --tasks-dir tasks
    agent-eval list --tasks-dir tasks
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .models import Tier
from .report import build_report, render_json, render_markdown
from .runner import missing_submission_run, run_task
from .scoring import overall_score, score_task
from .tasks import TaskValidationError, load_tasks


def _cmd_list(args: argparse.Namespace) -> int:
    tasks = load_tasks(Path(args.tasks_dir))
    for task in tasks:
        weights = ", ".join(f"{t.value}={w:g}" for t, w in task.tier_weights.items())
        print(f"{task.id}: {task.title} (timeout {task.timeout_seconds:g}s; weights {weights})")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    """Every reference solution must score 100 against its own hidden tests."""
    tasks = load_tasks(Path(args.tasks_dir))
    failures = 0
    for task in tasks:
        run = run_task(task, task.reference_path, candidate="reference")
        score = score_task(run)
        if run.setup_error is not None:
            print(f"FAIL {task.id}: {run.setup_error.splitlines()[0]}")
            failures += 1
            continue
        # Judge the outcomes, not the rounded score: when one failed test
        # costs less than 0.05 points the rounded score still shows 100.0.
        failed = [r.node_id for r in run.results if r.outcome != "passed"]
        if failed:
            print(f"FAIL {task.id}: reference scores {score.score:.1f}, failing: {failed}")
            failures += 1
        elif score.score != 100.0:
            # every test passed yet the score is not perfect: the tested
            # tiers carry no rubric weight, so the rubric scores it zero
            print(f"FAIL {task.id}: tests pass but score is {score.score:.1f} — tested tiers carry no rubric weight")
            failures += 1
        elif run.timed_out:
            print(f"FAIL {task.id}: reference timed out — budget too tight or tests too heavy")
            failures += 1
        else:
            total = sum(1 for _ in run.results)
            print(f"ok   {task.id}: reference scores 100.0 ({total} hidden tests)")
    return 1 if failures else 0


def _cmd_run(args: argparse.Namespace) -> int:
    tasks_dir = Path(args.tasks_dir)
    candidates_dir = Path(args.candidates_dir)
    out_dir = Path(args.out)
    if not candidates_dir.is_dir():
        print(f"error: candidates directory {candidates_dir} does not exist", file=sys.stderr)
        return 2
    candidate_dirs = sorted(d for d in candidates_dir.iterdir() if d.is_dir())
    if not candidate_dirs:
        print(f"error: no candidates under {candidates_dir}", file=sys.stderr)
        return 2

    tasks = load_tasks(tasks_dir)
    runs = []
    scores = []
    for candidate_dir in candidate_dirs:
        candidate = candidate_dir.name
        for task in tasks:
            submission = candidate_dir / f"{task.id}.py"
            if submission.is_file():
                run = run_task(task, submission, candidate, timeout_scale=args.timeout_scale)
            else:
                run = missing_submission_run(task, candidate)
            runs.append(run)
            score = score_task(run)
            scores.append(score)
            status = f"{score.score:.1f}"
            if run.setup_error:
                status += f" ({run.setup_error.splitlines()[0][:60]})"
            print(f"{candidate} × {task.id}: {status}")

    report = build_report(runs, scores)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(render_markdown(report))
    (out_dir / "report.json").write_text(render_json(report))
    print()
    for candidate in report.candidates:
        candidate_scores = [s for s in scores if s.candidate == candidate]
        print(f"{candidate}: overall {overall_score(candidate_scores):.1f}/100")
    print(f"\nreport written to {out_dir}/report.md and {out_dir}/report.json")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent-eval",
        description="Evaluate AI coding agents on tasks with hidden tiered tests.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_tasks_dir(p: argparse.ArgumentParser) -> None:
        p.add_argument("--tasks-dir", default="tasks", help="directory holding task folders")

    p_list = sub.add_parser("list", help="list available tasks")
    add_tasks_dir(p_list)
    p_list.set_defaults(func=_cmd_list)

    p_validate = sub.add_parser(
        "validate", help="check every reference solution scores 100 against its hidden tests"
    )
    add_tasks_dir(p_validate)
    p_validate.set_defaults(func=_cmd_validate)

    p_run = sub.add_parser("run", help="evaluate candidates and write a report")
    add_tasks_dir(p_run)
    p_run.add_argument(
        "--candidates-dir",
        required=True,
        help="directory of candidate folders, each holding <task_id>.py submissions",
    )
    p_run.add_argument("--out", default="results", help="output directory for report.md/json")
    p_run.add_argument(
        "--timeout-scale",
        type=float,
        default=1.0,
        help="multiply every task's timeout budget (useful on slow machines)",
    )
    p_run.set_defaults(func=_cmd_run)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except TaskValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
