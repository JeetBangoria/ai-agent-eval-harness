"""Passes the basics, but computes p95 with the wrong rank (off-by-one)."""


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
            "p95_latency": ordered[int(0.95 * count)],  # nearest-rank is ceil(0.95*n)-1
        }
    return out
