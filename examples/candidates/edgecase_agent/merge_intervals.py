"""Passes the basics, but does not merge merely-touching intervals, mutates
the input list, and never validates inverted intervals."""


def merge_intervals(intervals):
    intervals.sort()  # mutates the caller's list
    merged = []
    for start, end in intervals:
        if merged and start < merged[-1][1]:  # touching (start == end) fails to merge
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged
