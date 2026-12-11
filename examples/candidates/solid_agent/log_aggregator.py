"""A correct, efficient submission."""

import math


def _parse(line):
    parts = line.split()
    if len(parts) != 5:
        return None
    _, _, path, status, latency = parts
    try:
        return path, int(status), float(latency)
    except ValueError:
        return None


def summarize(lines):
    per_endpoint = {}
    for line in lines:
        parsed = _parse(line)
        if parsed is None:
            continue
        path, status, latency = parsed
        entry = per_endpoint.setdefault(path, [0, 0, []])
        entry[0] += 1
        entry[1] += 1 if status >= 400 else 0
        entry[2].append(latency)

    out = {}
    for path, (count, errors, latencies) in per_endpoint.items():
        ordered = sorted(latencies)
        out[path] = {
            "count": count,
            "error_rate": errors / count,
            "avg_latency": sum(ordered) / count,
            "p95_latency": ordered[math.ceil(0.95 * count) - 1],
        }
    return out
