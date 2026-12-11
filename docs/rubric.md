# Scoring rubric design

Evaluating a coding agent on pass/fail alone throws away most of the signal:
two submissions that both "fail" can fail in completely different ways, and a
submission that passes every happy-path test can still be wrong. This document
is the rubric the harness implements and the reasoning behind each choice.

## Tiers

Hidden tests are divided into three tiers by name prefix
(`test_basic_*`, `test_edge_*`, `test_stress_*`):

| Tier | What it measures | Typical weight |
|---|---|---|
| `basic` | The core contract: does the obvious input produce the right output? | 0.50 |
| `edge` | Boundary semantics: inclusive/exclusive ends, empty input, invalid input handling, eviction order, off-by-one percentile ranks | 0.35 |
| `stress` | Efficiency and robustness at volume: hundreds of thousands of operations inside a wall-clock budget | 0.15 |

The weights encode a deliberate priority order. An agent that cannot produce
correct happy-path code gets little credit elsewhere. Edge cases carry a third
of the weight because that is where agent submissions actually differ — the
demo candidates in `examples/` exist to demonstrate exactly this. Stress gets
the smallest share: efficiency matters, but a correct-but-slow submission is
strictly more useful than a fast-but-wrong one, and the rubric should say so.

## Score math

Per task:

```
score = 100 * Σ(tier weight × tier pass fraction) / Σ(tier weights present)
```

Tiers with no tests are dropped from the denominator, so a task without a
stress tier is not silently penalized. A submission that cannot be imported,
or was never delivered, scores 0 for the task. The candidate's overall score
is the mean of its task scores: with a small, deliberately calibrated task
set, equal weighting is easier to defend than invented per-task weights.

## Failure-mode taxonomy

Every failing test is classified into exactly one mode. The taxonomy is small
on purpose — each mode points at a different corrective action:

| Mode | Meaning | Corrective action |
|---|---|---|
| `wrong_output` | Assertion failed: code ran, wrong value | fix the logic |
| `crash` | A non-assertion exception escaped (e.g. `ValueError` on malformed input) | handle the input class |
| `timeout` | Tier exceeded its wall-clock budget | fix the algorithm |
| `import_error` | Submission cannot be collected at all | fix the module itself |
| `missing_implementation` | Required symbol absent, or no file submitted | scope/instruction failure |

Classification is heuristic — pytest failure text is parsed, not inferred by a
model — which keeps the harness deterministic, fast and free of API keys. The
trade-off: exotic failures can land in the wrong bucket. The classifier errs
toward `wrong_output`, the most common case, and every classification ships
with the underlying traceback excerpt in the report so a human can audit it.

## Timeout semantics

Each tier runs as its own subprocess with its own wall-clock budget
(`timeout_seconds` in `task.yaml`). If a tier is killed, every test in it that
never reported an outcome counts as a timeout failure — partial junit output
is never written, so guessing would be worse. This makes efficiency effectively
all-or-nothing per tier, which is honest: a stress suite that takes 10x its
budget cannot tell you which individual tests "would have" passed.

## What this rubric deliberately does not measure

- **Code style, naming, structure** — meaningful evaluation needs judgment, not
  heuristics; an LLM-as-judge dimension is natural future work.
- **Process** — how the agent got to its answer (tool calls, iterations) is out
  of scope; the harness scores artifacts, not transcripts.
- **Security isolation** — submissions run as subprocesses, not in containers.
  Untrusted submissions belong behind a real sandbox boundary.
