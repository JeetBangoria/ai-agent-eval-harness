"""A correct, efficient submission."""

from collections import deque


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float) -> None:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be an integer >= 1")
        if not isinstance(window_seconds, (int, float)) or isinstance(window_seconds, bool) or window_seconds <= 0:
            raise ValueError("window_seconds must be a number > 0")
        self.limit = limit
        self.window = float(window_seconds)
        self._log: dict[str, deque[float]] = {}

    def allow(self, user_id: str, now: float) -> bool:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        log = self._log.setdefault(user_id, deque())
        cutoff = now - self.window
        while log and log[0] <= cutoff:
            log.popleft()
        if len(log) >= self.limit:
            return False
        log.append(now)
        return True
