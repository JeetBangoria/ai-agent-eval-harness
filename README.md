# ai-agent-eval-harness

A small Python harness for evaluating AI coding agents — and a working example
of how agent evaluation is put together.

An evaluated agent receives only a task prompt. The harness runs its submission
against **hidden, tiered tests** in isolated subprocesses, scores it with a
**weighted rubric** (basic correctness, edge cases, stress/efficiency),
classifies every failure into a small **failure-mode taxonomy** (wrong output,
crash, timeout, import error, missing implementation), and renders a Markdown +
JSON report.

## Quickstart

```bash
pip install -e .

# sanity-check the task set: every reference solution must score 100
agent-eval validate --tasks-dir tasks

# evaluate the three demo candidates and write a report
agent-eval run --tasks-dir tasks --candidates-dir examples/candidates --out results/
```

`results/report.md` is the human-readable output; `results/report.json` is the
same data for downstream tooling.

## Sample output

Evaluating the demo candidates — a solid one, one that nails the happy path but
botches boundary semantics, and a brittle one — produces:

```
| Candidate      | Overall score | Tests passed | Dominant failure mode |
|----------------|---------------|--------------|-----------------------|
| solid_agent    | 100.0         | 69/69        | —                     |
| edgecase_agent | 81.4          | 47/69        | wrong_output          |
| brittle_agent  | 63.9          | 44/51        | timeout               |
```

and a per-mode breakdown with traceback excerpts, e.g.:

```
### crash — 3 test(s) on 1 task(s): `log_aggregator`
E   ValueError: not enough values to unpack (expected 5, got 4)
### timeout — 4 test(s) on 2 task(s): `lru_cache`, `sliding_window_rate_limiter`
### missing_implementation — 1 test(s) on 1 task(s): `merge_intervals`
```

The full generated report is at `examples/sample_report.md`.

## How it works

```
tasks/<task_id>/          candidates/<name>/<task_id>.py
  prompt.md      ──────►  (the only thing an evaluated agent sees)
  hidden_tests.py         submission graded in isolation:
  reference.py              collect → run basic → run edge → run stress
  task.yaml                   (each tier its own subprocess + time budget)
        │                          │
        ▼                          ▼
   weighted rubric  ◄──  failure-mode classification (per test)
        │
        ▼
   report.md / report.json
```

- **Hidden tests**: agents see only the prompt; the tests that grade them are
  never exposed. Tests are tiered by name (`test_basic_*`, `test_edge_*`,
  `test_stress_*`).
- **Isolation**: each tier is its own `pytest` subprocess with its own
  wall-clock budget, so a pathologically slow submission can only zero the
  tier it is running — it cannot starve the other tiers.
- **Scoring**: per task, `100 * Σ(weight × pass fraction)` over the tiers
  present; overall score is the mean across tasks. See
  [docs/rubric.md](docs/rubric.md) for the design rationale and taxonomy.
- **Determinism**: no model calls anywhere — classification parses pytest
  output, so runs are reproducible and free of API keys.

## Adding a task

1. Create `tasks/<task_id>/` with `prompt.md`, `reference.py`,
   `hidden_tests.py` and a `task.yaml` (timeout, tier weights, required
   symbols).
2. Name every hidden test `test_basic_*`, `test_edge_*` or `test_stress_*`.
3. Run `agent-eval validate`: your reference must score 100.

## Repository layout

- `src/agent_eval/` — the harness: task loader, sandboxed runner, rubric scoring, failure-mode classification, report rendering, CLI
- `tasks/` — four calibrated tasks (rate limiter, interval merging, LRU cache, log aggregation) with 69 hidden tests total
- `examples/candidates/` — three demo submissions used above
- `examples/sample_report.md` — a full generated report
- `tests/` — the harness's own test suite

## Limitations and next steps

- Process isolation is not a security sandbox; untrusted submissions need
  containers. Stress budgets are wall-clock and machine-relative.
- No quality/judgment dimension (style, structure) — LLM-as-judge is the
  natural extension.
- Artifact-only: the harness scores submissions, not agent transcripts.

## License

MIT
