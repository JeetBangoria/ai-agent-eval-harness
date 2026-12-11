"""End-to-end runner tests using the toy fixture task."""

import os
import sys
import time
from pathlib import Path

import pytest

from agent_eval.models import FailureMode, Task, Tier
from agent_eval.runner import missing_submission_run, run_task
from agent_eval.tasks import load_task

FIXTURES = Path(__file__).parent / "fixtures"
TASK = load_task(FIXTURES / "tasks" / "toy_scale")
CANDIDATES = FIXTURES / "candidates"
PERFECT = CANDIDATES / "perfect" / "toy_scale.py"


def run(candidate: str, timeout_scale: float = 1.0):
    return run_task(TASK, CANDIDATES / candidate / "toy_scale.py", candidate, timeout_scale)


def make_custom_task(tmp_path: Path, tests_src: str, timeout_seconds: float = 30.0) -> Task:
    """A minimal well-formed task whose hidden tests are the given source."""
    (tmp_path / "hidden_tests.py").write_text(tests_src)
    reference = tmp_path / "reference.py"
    reference.write_text(PERFECT.read_text())
    return Task(
        id="custom",
        title="Custom",
        path=tmp_path,
        prompt_path=tmp_path / "prompt.md",
        reference_path=reference,
        tests_path=tmp_path / "hidden_tests.py",
        timeout_seconds=timeout_seconds,
        tier_weights={Tier.BASIC: 0.5, Tier.EDGE: 0.35, Tier.STRESS: 0.15},
        required_symbols=("scale",),
    )


def test_perfect_submission_passes_everything():
    result = run("perfect")
    assert result.setup_error is None
    assert not result.timed_out
    assert len(result.results) == 7
    assert all(r.outcome == "passed" for r in result.results)
    assert {r.tier for r in result.results} == {Tier.BASIC, Tier.EDGE, Tier.STRESS}


def test_buggy_submission_fails_edge_tier_only():
    result = run("buggy")
    failed = [r for r in result.results if r.outcome != "passed"]
    assert [r.node_id for r in failed] == ["hidden_tests.py::test_edge_negative_factor"]
    assert failed[0].failure_mode is FailureMode.WRONG_OUTPUT
    assert failed[0].exception_type is None


def test_crashing_submission_classified_as_crash():
    result = run("crashing")
    crashed = [r for r in result.results if r.failure_mode is FailureMode.CRASH]
    assert crashed, "expected at least one crash-classified failure"
    assert all(r.exception_type == "IndexError" for r in crashed)
    # the crash happens only on the empty-input edge case; basics still pass
    assert any(r.node_id.endswith("test_basic_multiplies_each_element") and r.outcome == "passed" for r in result.results)


def test_missing_required_symbol():
    result = run("missing_symbol")
    failed = [r for r in result.results if r.outcome != "passed"]
    assert failed
    assert all(r.failure_mode is FailureMode.MISSING_IMPLEMENTATION for r in failed)
    assert all(r.exception_type == "AttributeError" for r in failed)


def test_syntax_error_surfaces_as_setup_error():
    result = run("broken_import")
    assert result.setup_error is not None
    assert result.results == []


def test_timeout_zeroes_only_the_slow_tier():
    result = run("slow", timeout_scale=0.05)  # 1.5s budget per tier; slow candidate sleeps 30s
    assert result.timed_out
    stress = [r for r in result.results if r.tier is Tier.STRESS]
    assert stress and all(r.failure_mode is FailureMode.TIMEOUT for r in stress)
    basic = [r for r in result.results if r.tier is Tier.BASIC]
    assert basic and all(r.outcome == "passed" for r in basic)


def test_timeout_run_finishes_quickly():
    started = time.monotonic()
    run("slow", timeout_scale=0.05)
    assert time.monotonic() - started < 15


def test_results_carry_durations():
    result = run("perfect")
    assert all(r.duration >= 0 for r in result.results)
    assert sum(r.duration for r in result.results) > 0


def test_class_based_tests_run(tmp_path):
    task = make_custom_task(
        tmp_path,
        "import solution\n\n"
        "class TestBasic:\n"
        "    def test_basic_scales(self):\n"
        "        assert solution.scale([1, 2], 2) == [2, 4]\n\n"
        "class TestEdge:\n"
        "    def test_edge_zero_factor(self):\n"
        "        assert solution.scale([3], 0) == [0]\n",
    )
    result = run_task(task, PERFECT, "perfect")
    assert result.setup_error is None
    assert {r.node_id for r in result.results} == {
        "hidden_tests.py::TestBasic::test_basic_scales",
        "hidden_tests.py::TestEdge::test_edge_zero_factor",
    }
    assert all(r.outcome == "passed" for r in result.results)
    assert {r.tier for r in result.results} == {Tier.BASIC, Tier.EDGE}


def test_param_id_with_other_tier_prefix_not_double_counted(tmp_path):
    # the parameter id contains "test_edge_"; a substring -k filter would run
    # this basic-tier test in the edge-tier run too and count it twice
    task = make_custom_task(
        tmp_path,
        "import pytest\nimport solution\n\n"
        '@pytest.mark.parametrize("factor", [2], ids=["test_edge_looking_param"])\n'
        "def test_basic_scales(factor):\n"
        "    assert solution.scale([1], factor) == [2]\n\n"
        "def test_edge_zero():\n"
        "    assert solution.scale([1], 0) == [0]\n",
    )
    result = run_task(task, PERFECT, "perfect")
    assert result.setup_error is None
    node_ids = sorted(r.node_id for r in result.results)
    assert node_ids == [
        "hidden_tests.py::test_basic_scales[test_edge_looking_param]",
        "hidden_tests.py::test_edge_zero",
    ]
    assert all(r.outcome == "passed" for r in result.results)


def test_param_id_containing_colons_keeps_tier(tmp_path):
    # "scale::factor" contains "::"; naive component splitting reads the id's
    # suffix as the test name and the test loses its tier
    task = make_custom_task(
        tmp_path,
        "import pytest\nimport solution\n\n"
        '@pytest.mark.parametrize("factor", [2], ids=["scale::factor"])\n'
        "def test_basic_scales(factor):\n"
        "    assert solution.scale([1], factor) == [2]\n",
    )
    result = run_task(task, PERFECT, "perfect")
    assert result.setup_error is None
    assert len(result.results) == 1
    assert result.results[0].tier is Tier.BASIC
    assert result.results[0].outcome == "passed"


def test_skipped_tests_earn_no_credit(tmp_path):
    task = make_custom_task(
        tmp_path,
        "import pytest\nimport solution\n\n"
        "def test_basic_scales():\n"
        "    assert solution.scale([1], 2) == [2]\n\n"
        '@pytest.mark.skip(reason="not ready")\n'
        "def test_edge_placeholder():\n"
        "    assert False\n",
    )
    result = run_task(task, PERFECT, "perfect")
    outcomes = {r.node_id.split("::")[-1]: r.outcome for r in result.results}
    assert outcomes == {"test_basic_scales": "passed", "test_edge_placeholder": "skipped"}


def test_pytest_dying_mid_tier_yields_crashes_not_abort(tmp_path):
    # os._exit kills the pytest subprocess before junit XML is written
    task = make_custom_task(
        tmp_path,
        "import os\nimport solution\n\n"
        "def test_basic_a():\n"
        "    assert solution.scale([1], 2) == [2]\n\n"
        "def test_basic_b_suicide():\n"
        "    os._exit(1)\n",
    )
    result = run_task(task, PERFECT, "perfect")
    assert result.setup_error is None
    assert len(result.results) == 2
    assert all(r.failure_mode is FailureMode.CRASH for r in result.results)


def test_untiered_tests_surface_as_setup_error(tmp_path):
    task = make_custom_task(
        tmp_path,
        "import solution\n\n"
        "def test_basic_scales():\n"
        "    assert solution.scale([1], 2) == [2]\n\n"
        "def test_untiered_helper():\n"
        "    assert True\n",
    )
    result = run_task(task, PERFECT, "perfect")
    assert result.setup_error is not None
    assert "tier naming convention" in result.setup_error
    assert "test_untiered_helper" in result.setup_error


def test_pytest_addopts_environment_does_not_break_collection(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTEST_ADDOPTS", "-q --tb=no")
    task = make_custom_task(
        tmp_path,
        "import solution\n\n"
        "def test_basic_scales():\n"
        "    assert solution.scale([1, 2], 3) == [3, 6]\n",
    )
    result = run_task(task, PERFECT, "perfect")
    assert result.setup_error is None
    assert len(result.results) == 1
    assert result.results[0].outcome == "passed"


def test_timed_out_submission_workers_are_killed(tmp_path):
    if not hasattr(os, "killpg"):
        pytest.skip("process groups are POSIX-only")
    pid_file = tmp_path / "worker.pid"
    task = make_custom_task(
        tmp_path,
        "import subprocess, sys, time\n"
        f"worker = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
        f"open({str(pid_file)!r}, 'w').write(str(worker.pid))\n"
        "\n"
        "def test_basic_hangs():\n"
        "    time.sleep(600)\n",
        timeout_seconds=3.0,
    )
    started = time.monotonic()
    result = run_task(task, PERFECT, "perfect")
    assert result.timed_out
    assert time.monotonic() - started < 30.0
    worker_pid = int(pid_file.read_text())
    deadline = time.monotonic() + 5
    while True:
        try:
            os.kill(worker_pid, 0)
        except ProcessLookupError:
            break  # worker was killed along with the pytest process
        assert time.monotonic() < deadline, "submission worker survived the tier timeout"
        time.sleep(0.05)


def test_daemonized_worker_cannot_stall_the_timeout_reap(tmp_path):
    if not hasattr(os, "killpg"):
        pytest.skip("process groups are POSIX-only")
    pid_file = tmp_path / "daemon.pid"
    task = make_custom_task(
        tmp_path,
        "import subprocess, sys, time\n"
        # daemonized into its own session: escapes the tier's process group
        # but keeps holding pytest's output pipes open
        "worker = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'],\n"
        "                          start_new_session=True)\n"
        f"open({str(pid_file)!r}, 'w').write(str(worker.pid))\n"
        "\n"
        "def test_basic_hangs():\n"
        "    time.sleep(600)\n",
        timeout_seconds=3.0,
    )
    started = time.monotonic()
    try:
        result = run_task(task, PERFECT, "perfect")
    finally:
        try:
            os.kill(int(pid_file.read_text()), 9)  # clean up the escaped worker
        except (ProcessLookupError, ValueError):
            pass
    assert result.timed_out
    assert time.monotonic() - started < 30.0


def test_undecodable_output_does_not_abort_the_run(tmp_path):
    task = make_custom_task(
        tmp_path,
        "import sys\n"
        "sys.stdout.buffer.write(b'\\xff\\xfe not utf-8\\n')\n"
        "sys.stdout.flush()\n"
        "\n"
        "def test_basic_ok():\n"
        "    assert True\n",
    )
    result = run_task(task, PERFECT, "perfect")
    assert result.setup_error is None
    assert len(result.results) == 1
    assert result.results[0].outcome == "passed"


def test_pytest_output_decodes_with_the_locale_encoding(tmp_path, monkeypatch):
    import locale as locale_mod

    from agent_eval import runner

    monkeypatch.setattr(locale_mod, "getpreferredencoding", lambda *a: "cp1252")
    proc = runner._run_pytest(
        [sys.executable, "-c", "import sys; sys.stdout.buffer.write('café'.encode('cp1252')); sys.stdout.flush()"],
        cwd=tmp_path,
        budget=10.0,
    )
    assert proc.stdout == "café"


def test_missing_submission_run():
    result = missing_submission_run(TASK, "ghost")
    assert result.setup_error is not None
    assert "no submission file" in result.setup_error
