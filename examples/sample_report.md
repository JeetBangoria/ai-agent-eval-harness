# Evaluation report

Generated 2026-12-11T22:27:36+00:00 · 3 candidate(s) × 4 task(s)

## Leaderboard

| Candidate | Overall score | Tests passed | Dominant failure mode |
|---|---|---|---|
| solid_agent | 100.0 | 69/69 | — |
| edgecase_agent | 75.8 | 44/69 | wrong_output |
| brittle_agent | 63.9 | 44/51 | timeout |

## Score matrix

| Candidate | log_aggregator | lru_cache | merge_intervals | sliding_window_rate_limiter |
|---|---|---|---|---|
| solid_agent | 100.0 | 100.0 | 100.0 | 100.0 |
| edgecase_agent | 93.0 | 73.3 | 84.1 | 52.9 |
| brittle_agent | 85.5 | 85.0 | 0.0 | 85.0 |

## Failure-mode analysis

## Candidate: solid_agent

No failures — clean sweep.

- `log_aggregator` — **100.0** (basic 5/5, edge 10/10, stress 2/2)
- `lru_cache` — **100.0** (basic 4/4, edge 9/9, stress 2/2)
- `merge_intervals` — **100.0** (basic 5/5, edge 11/11, stress 2/2)
- `sliding_window_rate_limiter` — **100.0** (basic 5/5, edge 12/12, stress 2/2)

## Candidate: edgecase_agent

### wrong_output — 25 test(s) on 4 task(s): `log_aggregator`, `lru_cache`, `merge_intervals`, `sliding_window_rate_limiter`

`log_aggregator` · `hidden_tests.py::test_edge_p95_nearest_rank_exact_boundary`

>         # n=20 -> ceil(0.95*20)-1 = 18 -> the 19th smallest
>         latencies = [float(i) for i in range(1, 21)]
>         result = solution.summarize([line(latency=v) for v in latencies])
> >       assert result["/api/users"]["p95_latency"] == 19.0
> E       assert 20.0 == 19.0
> hidden_tests.py:48: AssertionError

`log_aggregator` · `hidden_tests.py::test_edge_p95_with_duplicate_values`

> def test_edge_p95_with_duplicate_values():
>         latencies = [5.0] * 19 + [100.0]
>         result = solution.summarize([line(latency=v) for v in latencies])
> >       assert result["/api/users"]["p95_latency"] == 5.0
> E       assert 100.0 == 5.0
> hidden_tests.py:62: AssertionError

- `log_aggregator` — **93.0** (basic 5/5, edge 8/10, stress 2/2)
- `lru_cache` — **73.3** (basic 4/4, edge 6/9, stress 0/2)
- `merge_intervals` — **84.1** (basic 5/5, edge 6/11, stress 2/2)
- `sliding_window_rate_limiter` — **52.9** (basic 5/5, edge 1/12, stress 0/2)

## Candidate: brittle_agent

### crash — 3 test(s) on 1 task(s): `log_aggregator`

`log_aggregator` · `hidden_tests.py::test_edge_malformed_lines_skipped`

>             parts = line.split()
>             if not parts:
>                 continue
> >           _ts, _method, path, status, latency = parts  # crashes on malformed lines
> E           ValueError: not enough values to unpack (expected 5, got 4)
> solution.py:13: ValueError

`log_aggregator` · `hidden_tests.py::test_edge_all_malformed_returns_empty`

>             parts = line.split()
>             if not parts:
>                 continue
> >           _ts, _method, path, status, latency = parts  # crashes on malformed lines
> E           ValueError: not enough values to unpack (expected 5, got 1)
> solution.py:13: ValueError

### timeout — 4 test(s) on 2 task(s): `lru_cache`, `sliding_window_rate_limiter`

`lru_cache` · `hidden_tests.py::test_stress_mixed_operations`

> tier exceeded its wall-clock budget

`lru_cache` · `hidden_tests.py::test_stress_scan_heavy_workload`

> tier exceeded its wall-clock budget

### missing_implementation — 1 test(s) on 1 task(s): `merge_intervals`

`merge_intervals` · `solution.py (whole submission)`

> no submission file merge_intervals.py

- `log_aggregator` — **85.5** (basic 5/5, edge 8/10, stress 1/2)
- `lru_cache` — **85.0** (basic 4/4, edge 9/9, stress 0/2)
- `merge_intervals` — **0.0** (no tests executed)
- `sliding_window_rate_limiter` — **85.0** (basic 5/5, edge 12/12, stress 0/2)
