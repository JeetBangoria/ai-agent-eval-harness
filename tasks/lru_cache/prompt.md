# LRU cache

Implement in `solution.py` a class `LRUCache`:

```python
cache = LRUCache(capacity=2)
cache.put("a", 1)
cache.get("a")    # -> 1
cache.get("zz")   # -> None  (missing keys never raise)
len(cache)        # -> 1
```

Rules:

- `capacity` must be an integer `>= 1`; otherwise the constructor raises
  `ValueError`.
- When `put` would grow the cache beyond capacity, evict the **least
  recently used** key first.
- Both `get` and `put` count as uses: either one makes its key the most
  recently used.
- `put` on an existing key updates its value and refreshes its recency — and
  must not grow the cache.
- `get` on a missing key returns `None` and changes nothing.
- Keys may be any hashable type, not just strings.

Efficiency requirement: `get` and `put` must be O(1) on average. The stress
tests perform hundreds of thousands of operations against capacities in the
thousands.
