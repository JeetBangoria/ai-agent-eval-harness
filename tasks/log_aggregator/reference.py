import math


def _parse(line):
    fields = line.split()
    if len(fields) != 5:
        return None
    _ts, _method, path, status, latency = fields
    try:
        status = int(status)
        latency = float(latency)
    except ValueError:
        return None
    return path, status, latency


def summarize(lines):
    endpoints: dict[str, dict] = {}
    for line in lines:
        parsed = _parse(line)
        if parsed is None:
            continue
        path, status, latency = parsed
        bucket = endpoints.setdefault(path, {"count": 0, "errors": 0, "latencies": []})
        bucket["count"] += 1
        bucket["errors"] += status >= 400
        bucket["latencies"].append(latency)

    result = {}
    for path, bucket in endpoints.items():
        latencies = sorted(bucket["latencies"])
        n = len(latencies)
        result[path] = {
            "count": bucket["count"],
            "error_rate": bucket["errors"] / bucket["count"],
            "avg_latency": sum(latencies) / n,
            "p95_latency": latencies[math.ceil(0.95 * n) - 1],
        }
    return result
