# Sliding-window rate limiter

Implement in `solution.py` a class `RateLimiter`:

```python
limiter = RateLimiter(limit=5, window_seconds=60.0)
allowed = limiter.allow("user-1", now=1000.0)  # -> True or False
```

`allow(user_id, now)` decides whether a request arriving at time `now`
(seconds, a float) fits the user's budget: at most `limit` previously
**allowed** requests may lie inside the trailing window
`(now - window_seconds, now]`.

Rules:

- The lower bound is **exclusive**, the upper bound inclusive: a request
  exactly `window_seconds` in the past no longer counts; a request at `now`
  does.
- Denied requests never consume budget.
- Budgets are per user: users never affect one another.
- For each user, successive `allow` calls arrive with non-decreasing `now`.
- `RateLimiter(limit, window_seconds)` raises `ValueError` unless `limit` is
  an integer `>= 1` and `window_seconds` is a number `> 0`.
- `allow` raises `ValueError` if `user_id` is empty or not a string.

Efficiency requirement: `allow` must run in amortized time proportional to the
number of events it expires — not proportional to the total request history.
The stress tests drive hundreds of thousands of requests through one instance.
