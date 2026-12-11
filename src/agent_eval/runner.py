"""Run a candidate submission against a task's hidden tests.

Isolation model: each tier (basic/edge/stress) is executed as a separate
``pytest`` subprocess in a fresh temporary directory containing only the
submission (renamed to ``solution.py``) and the hidden tests. Each tier gets
its own wall-clock budget, so a pathologically slow stress-tier submission
cannot eat the budget of the other tiers — and a timeout only zeroes the tier
it happened in.

This is process isolation, not a security sandbox: submissions run with the
harness's own user permissions. Untrusted code belongs in a container; see the
README's limitations section.
"""

from __future__ import annotations

import locale
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from .classify import classify_failure
from .models import FailureMode, Task, TaskRun, TestOutcome, Tier

SOLUTION_MODULE = "solution.py"
_COLLECT_BUDGET_SECONDS = 20.0


class RunnerError(RuntimeError):
    """The harness itself failed to execute pytest (not the candidate's fault)."""


def _test_name(node_id: str) -> str:
    """Bare test name without file, class or parametrization."""
    return node_id.split("[", 1)[0].split("::")[-1]


def _pytest_cmd(*args: object) -> list[str]:
    return [sys.executable, "-m", "pytest", *(str(a) for a in args)]


def _run_pytest(cmd: list[str], cwd: Path, budget: float) -> subprocess.CompletedProcess:
    # The harness controls pytest's output format; user-level PYTEST_ADDOPTS
    # (e.g. an extra -q) would change it and silently break result parsing.
    env = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}
    # Bytes, not text: a submission printing undecodable output must not
    # abort the evaluation halfway through a tier batch.
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        start_new_session=True,  # own process group so workers can be killed too
    )
    try:
        stdout_b, stderr_b = proc.communicate(timeout=budget)
    except subprocess.TimeoutExpired as exc:
        _kill_process_group(proc)
        _reap(proc)
        return exc  # type: ignore[return-value]
    except BaseException:
        # e.g. KeyboardInterrupt: pytest runs in its own session, so the
        # terminal interrupt never reaches it — kill it before propagating
        _kill_process_group(proc)
        _reap(proc)
        raise
    # pytest encodes its output with its own stdout encoding — the locale
    # default unless PYTHONIOENCODING overrides it (inherited either way)
    encoding = os.environ.get("PYTHONIOENCODING", "").split(":", 1)[0] or locale.getpreferredencoding(False)
    return subprocess.CompletedProcess(
        cmd,
        proc.returncode,
        stdout_b.decode(encoding, errors="replace"),
        stderr_b.decode(encoding, errors="replace"),
    )


def _reap(proc: subprocess.Popen) -> None:
    """Collect a killed pytest; never block on pipes leaked by workers."""
    try:
        proc.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        # A daemonized worker outside pytest's process group is holding the
        # output pipe. Closing the pipe can deadlock against the reader
        # thread still blocked on it (Windows), and the bytes are useless
        # either way — just reap pytest itself and leave the pipe alone.
        proc.wait()


def _kill_process_group(proc: subprocess.Popen) -> None:
    """Kill pytest and any worker processes the submission spawned."""
    if hasattr(os, "killpg"):
        import signal

        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    proc.kill()  # no-op if already dead; the portable path on Windows


def _parse_junit(xml_path: Path) -> list[TestOutcome]:
    tree = ET.parse(xml_path)
    results: list[TestOutcome] = []
    for case in tree.getroot().iter("testcase"):
        name = case.get("name", "")
        classname = case.get("classname", "")
        parts = classname.split(".") if classname else ["hidden_tests"]
        node_id = "::".join([f"{parts[0]}.py", *parts[1:], name])
        duration = float(case.get("time", 0.0))
        tier = Tier.from_test_name(_test_name(node_id))
        if tier is None:
            raise RunnerError(
                f"test {name!r} does not follow the tier naming convention "
                "(test_basic_* / test_edge_* / test_stress_*)"
            )
        skipped = case.find("skipped")
        failure = case.find("failure")
        error = case.find("error")
        if skipped is not None:
            outcome = "skipped"
            message = skipped.get("message") or ""
            mode, exc_type = None, None
        elif failure is None and error is None:
            outcome = "passed"
            message = ""
            mode, exc_type = None, None
        else:
            element = failure if failure is not None else error
            outcome = "failed" if failure is not None else "error"
            message = (element.text or "") or (element.get("message") or "")
            mode, exc_type = classify_failure(message)
        results.append(
            TestOutcome(
                node_id=node_id,
                tier=tier,
                outcome=outcome,
                duration=duration,
                message=message,
                failure_mode=mode,
                exception_type=exc_type,
            )
        )
    return results


def _collect_node_ids(tests_copy: Path, cwd: Path) -> list[str]:
    """List test node ids; raises RunnerError on collection/import failure."""
    proc = _run_pytest(
        _pytest_cmd(tests_copy, "--collect-only", "-q", "-p", "no:cacheprovider"),
        cwd=cwd,
        budget=_COLLECT_BUDGET_SECONDS,
    )
    if isinstance(proc, subprocess.TimeoutExpired):
        raise RunnerError("test collection timed out (module-level code hangs?)")
    output = proc.stdout + proc.stderr
    if proc.returncode != 0:
        lines = output.strip().splitlines()
        summary = lines[0] if lines else f"pytest collection exited {proc.returncode}"
        raise RunnerError(f"hidden tests do not collect: {summary}\n{output.strip()}")
    return [
        line.strip()
        for line in proc.stdout.splitlines()
        if "::" in line and not line.startswith(("=", "warnings"))
    ]


def run_task(
    task: Task,
    candidate_file: Path,
    candidate: str,
    timeout_scale: float = 1.0,
) -> TaskRun:
    """Run one candidate file against one task's hidden tests."""
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="agent_eval_") as sandbox:
        sandbox_path = Path(sandbox)
        solution_copy = sandbox_path / SOLUTION_MODULE
        tests_copy = sandbox_path / task.tests_path.name
        shutil.copy(candidate_file, solution_copy)
        shutil.copy(task.tests_path, tests_copy)

        try:
            node_ids = _collect_node_ids(tests_copy, sandbox_path)
        except RunnerError as exc:
            return TaskRun(
                task=task,
                candidate=candidate,
                results=[],
                wall_time=time.monotonic() - started,
                setup_error=str(exc),
            )
        tier_of = {node: Tier.from_test_name(_test_name(node)) for node in node_ids}
        untiered = [node for node, tier in tier_of.items() if tier is None]
        if untiered:
            return TaskRun(
                task=task,
                candidate=candidate,
                results=[],
                wall_time=time.monotonic() - started,
                setup_error="tests outside the tier naming convention "
                "(test_basic_* / test_edge_* / test_stress_*): " + ", ".join(untiered),
            )

        results: list[TestOutcome] = []
        timed_out = False
        seen: set[str] = set()
        budget = task.timeout_seconds * timeout_scale
        for tier in Tier:
            tier_nodes = [node for node in node_ids if tier_of[node] is tier]
            if not tier_nodes:
                continue
            xml_path = sandbox_path / f"results_{tier.value}.xml"
            proc = _run_pytest(
                _pytest_cmd(
                    *tier_nodes,
                    f"--junitxml={xml_path}",
                    "-p",
                    "no:cacheprovider",
                    "-q",
                ),
                cwd=sandbox_path,
                budget=budget,
            )
            if isinstance(proc, subprocess.TimeoutExpired):
                timed_out = True
                continue  # partial junit output is not written; tier scored below
            try:
                tier_results = _parse_junit(xml_path)
            except (OSError, ET.ParseError):
                # pytest died before or while writing the report (e.g. the
                # submission called os._exit); the tier's tests reconcile as
                # crashes below instead of aborting the whole evaluation
                tier_results = []
            for result in tier_results:
                results.append(result)
                seen.add(result.node_id)

        # Tests with no recorded outcome never finished: count them as timeouts
        # when the tier was killed, otherwise as crashes (defensive; pytest
        # normally reports every executed test).
        for node in node_ids:
            if node in seen:
                continue
            tier = tier_of[node]
            assert tier is not None  # guaranteed by the untiered check above
            mode = FailureMode.TIMEOUT if timed_out else FailureMode.CRASH
            results.append(
                TestOutcome(
                    node_id=node,
                    tier=tier,
                    outcome="failed",
                    duration=0.0,
                    message="tier exceeded its wall-clock budget"
                    if mode is FailureMode.TIMEOUT
                    else "test outcome missing from pytest report",
                    failure_mode=mode,
                )
            )

        return TaskRun(
            task=task,
            candidate=candidate,
            results=results,
            wall_time=time.monotonic() - started,
            timed_out=timed_out,
        )


def missing_submission_run(task: Task, candidate: str) -> TaskRun:
    """A candidate that did not submit a file for a task scores zero."""
    return TaskRun(
        task=task,
        candidate=candidate,
        results=[],
        wall_time=0.0,
        setup_error=f"no submission file {task.id}.py",
    )
