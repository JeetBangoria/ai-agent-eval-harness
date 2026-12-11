"""Render evaluation results as JSON and Markdown.

The Markdown report is the deliverable a human reads: a leaderboard, a score
matrix, then the failure-mode analysis — which failure modes each candidate
hit, on which tasks, with example excerpts.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from .models import FailureMode, TaskRun, TaskScore, Tier
from .scoring import overall_score

_EXCERPT_LINES = 6


@dataclass
class Report:
    generated_at: str
    candidates: list[str]
    task_ids: list[str]
    scores: list[TaskScore]
    runs: list[TaskRun]

    def score_for(self, candidate: str, task_id: str) -> TaskScore | None:
        for score in self.scores:
            if score.candidate == candidate and score.task_id == task_id:
                return score
        return None

    def run_for(self, candidate: str, task_id: str) -> TaskRun | None:
        for run in self.runs:
            if run.candidate == candidate and run.task.id == task_id:
                return run
        return None


def build_report(runs: list[TaskRun], scores: list[TaskScore]) -> Report:
    return Report(
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        candidates=sorted({s.candidate for s in scores}),
        task_ids=sorted({s.task_id for s in scores}),
        scores=scores,
        runs=runs,
    )


def _excerpt(message: str) -> str:
    lines = [line for line in message.splitlines() if line.strip()]
    tail = lines[-_EXCERPT_LINES:]
    return "\n".join(f"> {line}" for line in tail)


def _failure_mode_sections(report: Report, candidate: str) -> list[str]:
    mode_buckets: dict[FailureMode, list[tuple[str, str, str]]] = {}
    for run in report.runs:
        if run.candidate != candidate:
            continue
        if run.setup_error is not None:
            mode = (
                FailureMode.MISSING_IMPLEMENTATION
                if "no submission file" in run.setup_error
                else FailureMode.IMPORT_ERROR
            )
            mode_buckets.setdefault(mode, []).append(
                (run.task.id, "solution.py (whole submission)", run.setup_error)
            )
        for result in run.results:
            if result.failure_mode is not None:
                mode_buckets.setdefault(result.failure_mode, []).append(
                    (run.task.id, result.node_id, result.message)
                )

    sections: list[str] = []
    for mode in FailureMode:
        entries = mode_buckets.get(mode)
        if not entries:
            continue
        tasks = sorted({task for task, _, _ in entries})
        lines = [
            f"### {mode.value} — {len(entries)} test(s) on {len(tasks)} task(s): "
            + ", ".join(f"`{t}`" for t in tasks)
        ]
        for task_id, node_id, message in entries[:2]:
            lines.append(f"\n`{task_id}` · `{node_id}`")
            if message.strip():
                lines.append("")
                lines.append(_excerpt(message))
        sections.append("\n".join(lines))
    return sections


def render_markdown(report: Report) -> str:
    lines: list[str] = [
        "# Evaluation report",
        "",
        f"Generated {report.generated_at} · {len(report.candidates)} candidate(s) "
        f"× {len(report.task_ids)} task(s)",
        "",
        "## Leaderboard",
        "",
        "| Candidate | Overall score | Tests passed | Dominant failure mode |",
        "|---|---|---|---|",
    ]
    ranked = sorted(
        report.candidates,
        key=lambda c: overall_score([s for s in report.scores if s.candidate == c]),
        reverse=True,
    )
    for candidate in ranked:
        scores = [s for s in report.scores if s.candidate == candidate]
        overall = overall_score(scores)
        passed = sum(t.passed for s in scores for t in s.tiers)
        total = sum(t.total for s in scores for t in s.tiers)
        modes: dict[FailureMode, int] = {}
        for s in scores:
            for mode, count in s.failure_modes.items():
                modes[mode] = modes.get(mode, 0) + count
        dominant = max(modes, key=lambda m: (modes[m], m.value)).value if modes else "—"
        tests_cell = f"{passed}/{total}" if total else "0 (no tests executed)"
        lines.append(f"| {candidate} | {overall:.1f} | {tests_cell} | {dominant} |")

    lines += ["", "## Score matrix", "", "| Candidate |" + "".join(f" {t} |" for t in report.task_ids)]
    lines.append("|---|" + "---|" * len(report.task_ids))
    for candidate in ranked:
        cells = []
        for task_id in report.task_ids:
            score = report.score_for(candidate, task_id)
            cells.append(f" {score.score:.1f} |" if score else " — |")
        lines.append(f"| {candidate} |" + "".join(cells))

    lines += ["", "## Failure-mode analysis", ""]
    for candidate in ranked:
        lines.append(f"## Candidate: {candidate}")
        lines.append("")
        sections = _failure_mode_sections(report, candidate)
        lines.append("\n\n".join(sections) if sections else "No failures — clean sweep.")
        lines.append("")
        for task_id in report.task_ids:
            score = report.score_for(candidate, task_id)
            if score is None:
                continue
            tier_bits = []
            for tier in score.tiers:
                if tier.total == 0 and score.score == 0.0:
                    continue
                tier_bits.append(f"{tier.tier.value} {tier.passed}/{tier.total}")
            detail = ", ".join(tier_bits) if tier_bits else "no tests executed"
            lines.append(f"- `{task_id}` — **{score.score:.1f}** ({detail})")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _serialize(obj):
    if isinstance(obj, (FailureMode, Tier)):
        return obj.value
    raise TypeError(f"not serializable: {type(obj)}")


def render_json(report: Report) -> str:
    payload = {
        "generated_at": report.generated_at,
        "candidates": report.candidates,
        "task_ids": report.task_ids,
        "overall": {
            candidate: overall_score([s for s in report.scores if s.candidate == candidate])
            for candidate in report.candidates
        },
        "scores": [
            {
                "task_id": score.task_id,
                "candidate": score.candidate,
                "score": score.score,
                "tiers": [asdict(t) for t in score.tiers],
                "failure_modes": {mode.value: count for mode, count in score.failure_modes.items()},
            }
            for score in report.scores
        ],
        "runs": [
            {
                "task_id": run.task.id,
                "candidate": run.candidate,
                "wall_time": round(run.wall_time, 3),
                "timed_out": run.timed_out,
                "setup_error": run.setup_error,
                "results": [asdict(r) for r in run.results],
            }
            for run in report.runs
        ],
    }
    return json.dumps(payload, indent=2, default=_serialize) + "\n"
