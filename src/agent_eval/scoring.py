"""Weighted rubric scoring.

Per task, each tier contributes ``weight * pass_fraction``; the task score is
normalized to 0-100 over the tiers that actually contain tests (so a task
without a stress tier is not penalized for it). A submission that cannot be
imported or was never delivered scores 0. The overall candidate score is the
mean of task scores — every task counts equally, see docs/rubric.md.
"""

from __future__ import annotations

from .models import FailureMode, TaskRun, TaskScore, Tier, TierScore


def score_task(run: TaskRun) -> TaskScore:
    task = run.task

    if run.setup_error is not None:
        mode = (
            FailureMode.MISSING_IMPLEMENTATION
            if "no submission file" in run.setup_error
            else FailureMode.IMPORT_ERROR
        )
        return TaskScore(
            task_id=task.id,
            candidate=run.candidate,
            score=0.0,
            tiers=tuple(
                TierScore(tier=tier, passed=0, total=0, weight=task.tier_weights.get(tier, 0.0))
                for tier in Tier
                if tier in task.tier_weights
            ),
            failure_modes={mode: 1},
        )

    passed: dict[Tier, int] = {tier: 0 for tier in Tier}
    total: dict[Tier, int] = {tier: 0 for tier in Tier}
    modes: dict[FailureMode, int] = {}
    for result in run.results:
        total[result.tier] += 1
        if result.outcome == "passed":
            passed[result.tier] += 1
        elif result.failure_mode is not None:
            modes[result.failure_mode] = modes.get(result.failure_mode, 0) + 1

    tiers: list[TierScore] = []
    weight_sum = 0.0
    weighted = 0.0
    for tier in Tier:
        weight = task.tier_weights.get(tier, 0.0)
        if weight <= 0:
            continue
        tier_score = TierScore(tier=tier, passed=passed[tier], total=total[tier], weight=weight)
        tiers.append(tier_score)
        if total[tier] > 0:
            weight_sum += weight
            weighted += weight * tier_score.fraction

    score = 100.0 * weighted / weight_sum if weight_sum else 0.0
    return TaskScore(
        task_id=task.id,
        candidate=run.candidate,
        score=round(score, 1),
        tiers=tuple(tiers),
        failure_modes=modes,
    )


def overall_score(scores: list[TaskScore]) -> float:
    if not scores:
        return 0.0
    return round(sum(s.score for s in scores) / len(scores), 1)
