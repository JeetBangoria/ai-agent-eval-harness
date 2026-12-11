from collections import deque


class RateLimiter:
    def __init__(self, limit, window_seconds):
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be an integer >= 1")
        if not isinstance(window_seconds, (int, float)) or isinstance(window_seconds, bool):
            raise ValueError("window_seconds must be a number > 0")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be a number > 0")
        self._limit = limit
        self._window = float(window_seconds)
        self._events: dict[str, deque] = {}

    def allow(self, user_id, now):
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        events = self._events.setdefault(user_id, deque())
        horizon = now - self._window
        while events and events[0] <= horizon:  # lower bound exclusive: expired when t <= now - window
            events.popleft()
        if len(events) < self._limit:
            events.append(now)
            return True
        return False
