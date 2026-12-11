"""Passes the basics, but gets the window boundary wrong (inclusive lower
bound) and skips input validation."""

from collections import deque


class RateLimiter:
    def __init__(self, limit, window_seconds):
        self.limit = limit
        self.window = float(window_seconds)
        self._log = {}

    def allow(self, user_id, now):
        log = self._log.setdefault(user_id, deque())
        cutoff = now - self.window
        while log and log[0] < cutoff:  # off-by-boundary: t == now - window should expire
            log.popleft()
        if len(log) >= self.limit:
            return False
        log.append(now)
        return True
