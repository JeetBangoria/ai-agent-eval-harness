import math

import pytest

import solution


def line(path="/api/users", status=200, latency=10.0, ts="2026-01-02T03:04:05Z", method="GET"):
    return f"{ts} {method} {path} {status} {latency}"


# ---------- basic ----------

def test_basic_single_entry():
    result = solution.summarize([line()])
    assert result == {
        "/api/users": {"count": 1, "error_rate": 0.0, "avg_latency": 10.0, "p95_latency": 10.0}
    }


def test_basic_groups_by_endpoint():
    result = solution.summarize([line("/a"), line("/a"), line("/b")])
    assert set(result) == {"/a", "/b"}
    assert result["/a"]["count"] == 2
    assert result["/b"]["count"] == 1


def test_basic_error_rate_counts_status_ge_400():
    lines = [line(status=200), line(status=404), line(status=500), line(status=302)]
    assert solution.summarize(lines)["/api/users"]["error_rate"] == 0.5


def test_basic_avg_latency():
    lines = [line(latency=10.0), line(latency=20.0), line(latency=30.0)]
    assert solution.summarize(lines)["/api/users"]["avg_latency"] == 20.0


def test_basic_empty_input():
    assert solution.summarize([]) == {}


# ---------- edge ----------

def test_edge_p95_nearest_rank_exact_boundary():
    # n=20 -> ceil(0.95*20)-1 = 18 -> the 19th smallest
    latencies = [float(i) for i in range(1, 21)]
    result = solution.summarize([line(latency=v) for v in latencies])
    assert result["/api/users"]["p95_latency"] == 19.0


def test_edge_p95_small_n():
    for n in (1, 2, 3):
        latencies = [float(i) for i in range(1, n + 1)]
        expected = sorted(latencies)[math.ceil(0.95 * n) - 1]
        result = solution.summarize([line(latency=v) for v in latencies])
        assert result["/api/users"]["p95_latency"] == expected


def test_edge_p95_with_duplicate_values():
    latencies = [5.0] * 19 + [100.0]
    result = solution.summarize([line(latency=v) for v in latencies])
    assert result["/api/users"]["p95_latency"] == 5.0


def test_edge_blank_lines_skipped():
    lines = [line(), "", "   ", line()]
    assert solution.summarize(lines)["/api/users"]["count"] == 2


def test_edge_malformed_lines_skipped():
    malformed = [
        "2026-01-02T03:04:05Z GET /api/users 200",          # too few fields
        "2026-01-02T03:04:05Z GET /api/users 200 12.5 x",   # too many fields
        "2026-01-02T03:04:05Z GET /api/users two_hundred 12.5",  # non-int status
        "2026-01-02T03:04:05Z GET /api/users 200 fast",     # non-numeric latency
        "garbage",
    ]
    result = solution.summarize(malformed + [line()])
    assert result == {
        "/api/users": {"count": 1, "error_rate": 0.0, "avg_latency": 10.0, "p95_latency": 10.0}
    }


def test_edge_all_malformed_returns_empty():
    assert solution.summarize(["junk", ""]) == {}


def test_edge_accepts_a_generator():
    result = solution.summarize(line(latency=float(i)) for i in range(1, 11))
    assert result["/api/users"]["count"] == 10


def test_edge_status_399_is_not_an_error_but_400_is():
    lines = [line(status=399), line(status=400)]
    assert solution.summarize(lines)["/api/users"]["error_rate"] == 0.5


def test_edge_result_has_exactly_the_specified_keys():
    (stats,) = solution.summarize([line()]).values()
    assert set(stats) == {"count", "error_rate", "avg_latency", "p95_latency"}
    assert isinstance(stats["error_rate"], float)


def test_edge_extra_whitespace_between_fields():
    result = solution.summarize(["2026-01-02T03:04:05Z  GET   /api/users   200\t12.5"])
    assert result["/api/users"]["count"] == 1


# ---------- stress ----------

def test_stress_large_log_volume():
    def lines():
        for i in range(300_000):
            yield line(path=f"/api/ep{i % 50}", status=500 if i % 97 == 0 else 200, latency=float(i % 100))

    result = solution.summarize(lines())
    assert sum(s["count"] for s in result.values()) == 300_000
    assert len(result) == 50


def test_stress_interleaved_malformed_lines():
    def lines():
        for i in range(150_000):
            yield "malformed" if i % 3 == 0 else line(latency=float(i % 10))

    result = solution.summarize(lines())
    assert result["/api/users"]["count"] == 100_000
