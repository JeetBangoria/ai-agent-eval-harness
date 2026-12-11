"""Semantically correct, but rescans the full request history on every call —
fine in a demo, hopeless at volume."""


class RateLimiter:
    def __init__(self, limit, window_seconds):
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be an integer >= 1")
        if not isinstance(window_seconds, (int, float)) or isinstance(window_seconds, bool) or window_seconds <= 0:
            raise ValueError("window_seconds must be a number > 0")
        self.limit = limit
        self.window = float(window_seconds)
        self._history = {}

    def allow(self, user_id, now):
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        history = self._history.setdefault(user_id, [])
        cutoff = now - self.window
        live = [t for t in history if t > cutoff]  # full scan, nothing ever evicted
        if len(live) >= self.limit:
            return False
        history.append(now)
        return True
