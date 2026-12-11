import random
from collections import OrderedDict

import pytest

import solution


def make(capacity=2):
    return solution.LRUCache(capacity)


# ---------- basic ----------

def test_basic_put_then_get():
    cache = make()
    cache.put("a", 1)
    assert cache.get("a") == 1


def test_basic_missing_key_returns_none():
    assert make().get("nope") is None


def test_basic_evicts_oldest_when_full():
    cache = make(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("c", 3)
    assert cache.get("a") is None
    assert cache.get("b") == 2
    assert cache.get("c") == 3


def test_basic_len_reports_entries():
    cache = make(3)
    assert len(cache) == 0
    cache.put("a", 1)
    cache.put("b", 2)
    assert len(cache) == 2


# ---------- edge ----------

def test_edge_get_refreshes_recency():
    cache = make(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.get("a")            # a is now most recently used
    cache.put("c", 3)         # must evict b, not a
    assert cache.get("a") == 1
    assert cache.get("b") is None


def test_edge_put_existing_updates_value():
    cache = make(2)
    cache.put("a", 1)
    cache.put("a", 99)
    assert cache.get("a") == 99
    assert len(cache) == 1


def test_edge_put_existing_refreshes_recency():
    cache = make(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("a", 10)        # a refreshed; b is now oldest
    cache.put("c", 3)         # must evict b
    assert cache.get("b") is None
    assert cache.get("a") == 10
    assert cache.get("c") == 3


def test_edge_missing_get_does_not_change_order():
    cache = make(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("ghost") is None  # no recency change
    cache.put("c", 3)
    assert cache.get("a") is None      # a still oldest
    assert cache.get("b") == 2


def test_edge_capacity_one():
    cache = make(1)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") is None
    assert cache.get("b") == 2
    assert len(cache) == 1


def test_edge_zero_capacity_rejected():
    with pytest.raises(ValueError):
        make(0)


def test_edge_negative_capacity_rejected():
    with pytest.raises(ValueError):
        make(-3)


def test_edge_non_string_keys():
    cache = make(3)
    cache.put(1, "one")
    cache.put((2, 3), "tuple")
    cache.put(None, "none")
    assert cache.get(1) == "one"
    assert cache.get((2, 3)) == "tuple"
    assert cache.get(None) == "none"


def test_edge_eviction_chain_over_many_ops():
    cache = make(3)
    for i in range(10):
        cache.put(i, i * 10)
    # only the last three survive
    assert [cache.get(i) for i in range(7)] == [None] * 7
    assert [cache.get(i) for i in (7, 8, 9)] == [70, 80, 90]


# ---------- stress ----------

def test_stress_mixed_operations():
    cache = make(5_000)
    oracle = OrderedDict()
    rng = random.Random(7)
    for _ in range(300_000):
        key = rng.randrange(20_000)
        if rng.random() < 0.5:
            cache.put(key, key)
            oracle[key] = key
            oracle.move_to_end(key)
            if len(oracle) > 5_000:
                oracle.popitem(last=False)
        else:
            expected = oracle.get(key)
            assert cache.get(key) == expected
            if expected is not None:
                oracle.move_to_end(key)
    assert len(cache) == len(oracle)


def test_stress_scan_heavy_workload():
    cache = make(2_000)
    oracle = OrderedDict()
    for i in range(50_000):
        put_key, get_key = i % 3_000, (i * 7) % 3_000
        cache.put(put_key, i)
        oracle[put_key] = i
        oracle.move_to_end(put_key)
        if len(oracle) > 2_000:
            oracle.popitem(last=False)
        expected = oracle.get(get_key)
        assert cache.get(get_key) == expected
        if expected is not None:
            oracle.move_to_end(get_key)
