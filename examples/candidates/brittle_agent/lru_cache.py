"""Semantically correct, but O(n) per operation: every get/put linearly scans
an unordered list of entries."""


class LRUCache:
    def __init__(self, capacity):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValueError("capacity must be an integer >= 1")
        self.capacity = capacity
        self._entries = []  # list of (key, value), most recent at the end

    def _find(self, key):
        for i, (k, _v) in enumerate(self._entries):
            if k == key:
                return i
        return None

    def get(self, key):
        idx = self._find(key)
        if idx is None:
            return None
        k, v = self._entries.pop(idx)
        self._entries.append((k, v))
        return v

    def put(self, key, value):
        idx = self._find(key)
        if idx is not None:
            self._entries.pop(idx)
        elif len(self._entries) >= self.capacity:
            self._entries.pop(0)
        self._entries.append((key, value))

    def __len__(self):
        return len(self._entries)
