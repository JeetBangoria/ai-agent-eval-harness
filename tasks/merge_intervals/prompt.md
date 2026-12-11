# Merge overlapping intervals

Implement in `solution.py`:

```python
def merge_intervals(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]
```

Given closed intervals `[start, end]`, merge every pair that overlaps **or
touches**, and return the merged intervals sorted by start.

Rules:

- Touching intervals merge: `(1, 4)` and `(4, 7)` both contain the point 4,
  so the result is `(1, 7)`.
- The input is **not sorted** and may nest: `(1, 10)` swallows `(2, 3)`.
- A degenerate interval `(x, x)` is the single point `x` and merges normally.
- Do not mutate the input list.
- Raise `ValueError` if any interval has `start > end` — even if every other
  interval is valid.
- Empty input returns `[]`.
- Every output element is a `tuple`, and the output is sorted ascending by
  start, disjoint and non-touching.
