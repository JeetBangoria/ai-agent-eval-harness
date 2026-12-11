# Endpoint statistics from access logs

Implement in `solution.py`:

```python
def summarize(lines) -> dict[str, dict]
```

Each input line is one access-log entry:

```
2026-01-02T03:04:05Z GET /api/users 200 12.5
```

Five whitespace-separated fields: ISO-8601 UTC timestamp, HTTP method,
endpoint path, integer status code, float latency in milliseconds.

`lines` is any iterable of strings — possibly a generator — and may contain
blank or malformed lines. Skip those silently.

Return a dict mapping each endpoint path to exactly these keys:

- `count` — number of valid entries for the endpoint
- `error_rate` — fraction of entries with status `>= 400` (float in `[0, 1]`)
- `avg_latency` — mean latency in ms (float)
- `p95_latency` — 95th percentile by the **nearest-rank method**: sort
  latencies ascending, take the element at index `ceil(0.95 * n) - 1`

Rules:

- A line is malformed when it does not have exactly five fields, its status
  is not an integer, or its latency is not a number. Timestamps and methods
  are not validated.
- Empty input (or input where every line is malformed) returns `{}`.
- Return exact floats — rounding is the caller's business, not yours.
