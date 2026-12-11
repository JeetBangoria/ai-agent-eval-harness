"""No input validation (crashes on malformed lines) and recomputes the running
average from scratch after every line instead of keeping a running sum."""

import math


def summarize(lines):
    per_endpoint = {}
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        _ts, _method, path, status, latency = parts  # crashes on malformed lines
        entry = per_endpoint.setdefault(path, [0, 0, []])
        entry[0] += 1
        entry[1] += 1 if int(status) >= 400 else 0
        entry[2].append(float(latency))
        entry[2].sort()
        _avg_so_far = sum(entry[2]) / len(entry[2])  # recomputed per line, never reused

    out = {}
    for path, (count, errors, latencies) in per_endpoint.items():
        out[path] = {
            "count": count,
            "error_rate": errors / count,
            "avg_latency": sum(latencies) / count,
            "p95_latency": latencies[math.ceil(0.95 * count) - 1],
        }
    return out
