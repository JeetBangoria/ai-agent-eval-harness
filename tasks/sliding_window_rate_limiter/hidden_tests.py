from collections import deque

import pytest

import solution


def make(limit=3, window=10.0):
    return solution.RateLimiter(limit=limit, window_seconds=window)


# ---------- basic ----------

def test_basic_first_request_allowed():
    assert make().allow("u", 0.0) is True


def test_basic_requests_up_to_limit_allowed():
    limiter = make(limit=3)
    assert [limiter.allow("u", float(i)) for i in range(3)] == [True, True, True]


def test_basic_request_over_limit_denied():
    limiter = make(limit=2)
    assert limiter.allow("u", 0.0) is True
    assert limiter.allow("u", 1.0) is True
    assert limiter.allow("u", 2.0) is False


def test_basic_request_allowed_after_window_passes():
    limiter = make(limit=2, window=10.0)
    limiter.allow("u", 0.0)
    limiter.allow("u", 1.0)
    assert limiter.allow("u", 5.0) is False
    assert limiter.allow("u", 11.0) is True


def test_basic_users_are_independent():
    limiter = make(limit=1)
    assert limiter.allow("a", 0.0) is True
    assert limiter.allow("b", 0.5) is True
    assert limiter.allow("a", 1.0) is False


# ---------- edge ----------

def test_edge_lower_bound_is_exclusive():
    # request at t=0 expires exactly at t=window: window is (now-window, now]
    limiter = make(limit=1, window=10.0)
    assert limiter.allow("u", 0.0) is True
    assert limiter.allow("u", 10.0) is True


def test_edge_epsilon_inside_window_still_counts():
    limiter = make(limit=1, window=10.0)
    assert limiter.allow("u", 0.0) is True
    assert limiter.allow("u", 9.999) is False


def test_edge_denied_requests_do_not_consume_budget():
    limiter = make(limit=1, window=10.0)
    limiter.allow("u", 0.0)
    assert limiter.allow("u", 5.0) is False  # denied
    # the denied call at t=5 must not extend the lockout
    assert limiter.allow("u", 10.0) is True


def test_edge_window_is_trailing_not_fixed():
    # window slides continuously with `now`; it is not anchored to the first event
    limiter = make(limit=1, window=10.0)
    assert limiter.allow("u", 0.0) is True
    assert limiter.allow("u", 9.0) is False   # t=0 still inside (-1, 9]
    assert limiter.allow("u", 12.0) is True   # t=0 expired at t=10
    assert limiter.allow("u", 21.0) is False  # t=12 still inside (11, 21]
    assert limiter.allow("u", 22.0) is True   # t=12 expired exactly at t=22


def test_edge_limit_one():
    limiter = make(limit=1, window=5.0)
    assert limiter.allow("u", 0.0) is True
    assert limiter.allow("u", 4.9) is False
    assert limiter.allow("u", 5.0) is True


def test_edge_fractional_window():
    limiter = make(limit=1, window=0.5)
    assert limiter.allow("u", 100.0) is True
    assert limiter.allow("u", 100.49) is False
    assert limiter.allow("u", 100.5) is True


def test_edge_interleaved_users_expire_independently():
    limiter = make(limit=1, window=10.0)
    assert limiter.allow("a", 0.0) is True
    assert limiter.allow("b", 5.0) is True
    assert limiter.allow("a", 10.0) is True   # a's event expired
    assert limiter.allow("b", 14.9) is False  # b's still live
    assert limiter.allow("b", 15.0) is True


def test_edge_zero_limit_rejected():
    with pytest.raises(ValueError):
        make(limit=0)


def test_edge_negative_window_rejected():
    with pytest.raises(ValueError):
        make(window=-1.0)


def test_edge_zero_window_rejected():
    with pytest.raises(ValueError):
        make(window=0.0)


def test_edge_empty_user_id_rejected():
    with pytest.raises(ValueError):
        make().allow("", 0.0)


def test_edge_non_string_user_id_rejected():
    with pytest.raises(ValueError):
        make().allow(42, 0.0)


# ---------- stress ----------

def test_stress_single_user_high_volume():
    # the cap binds within seconds, so an implementation that never expires
    # old events both answers wrongly and accumulates a large history to scan
    limiter = make(limit=10_000, window=60.0)
    accepted = deque()
    for i in range(300_000):
        now = i * 0.001
        while accepted and accepted[0] <= now - 60.0:
            accepted.popleft()
        expected = len(accepted) < 10_000
        assert limiter.allow("u", now) is expected
        if expected:
            accepted.append(now)


def test_stress_many_users():
    limiter = make(limit=5, window=10.0)
    accepted = {f"user-{u}": deque() for u in range(100)}
    for tick in range(2_000):
        now = float(tick)
        for user in range(100):
            uid = f"user-{user}"
            live = accepted[uid]
            while live and live[0] <= now - 10.0:
                live.popleft()
            expected = len(live) < 5
            assert limiter.allow(uid, now) is expected
            if expected:
                live.append(now)
