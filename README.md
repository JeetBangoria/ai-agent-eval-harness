# ai-agent-eval-harness

A small Python harness for evaluating AI coding agents — and a working example
of how agent evaluation is put together.

An evaluated agent receives only a task prompt. The harness runs its submission
against **hidden, tiered tests** in isolated subprocesses, scores it with a
**weighted rubric** (basic correctness, edge cases, stress/efficiency),
classifies every failure into a small **failure-mode taxonomy** (wrong output,
crash, timeout, import error, missing implementation), and renders a Markdown +
JSON report.

## Layout

- `src/agent_eval/` — the harness: task loader, sandboxed runner, rubric scoring, failure-mode classification, report rendering, CLI
- `tasks/` — coding tasks, each with a prompt, hidden tiered tests and a reference solution
- `examples/candidates/` — demo submissions (a solid one, one that fails edge cases, a brittle one)
- `tests/` — the harness's own test suite

## License

MIT
