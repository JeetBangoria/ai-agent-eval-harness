import random

import pytest

import solution


def merge(intervals):
    return solution.merge_intervals(intervals)


# ---------- basic ----------

def test_basic_overlapping_pair_merges():
    assert merge([(1, 3), (2, 5)]) == [(1, 5)]


def test_basic_disjoint_intervals_stay_separate():
    assert merge([(1, 2), (5, 8)]) == [(1, 2), (5, 8)]


def test_basic_output_sorted_by_start():
    assert merge([(5, 8), (1, 2)]) == [(1, 2), (5, 8)]


def test_basic_chain_of_overlaps_merges_to_one():
    assert merge([(1, 4), (2, 6), (5, 9), (8, 12)]) == [(1, 12)]


def test_basic_empty_input():
    assert merge([]) == []


# ---------- edge ----------

def test_edge_touching_intervals_merge():
    assert merge([(1, 4), (4, 7)]) == [(1, 7)]


def test_edge_point_touches_interval():
    assert merge([(2, 2), (1, 3)]) == [(1, 3)]


def test_edge_nested_interval_swallowed():
    assert merge([(1, 10), (2, 3), (4, 5)]) == [(1, 10)]


def test_edge_degenerate_point_intervals():
    assert merge([(5, 5), (1, 1)]) == [(1, 1), (5, 5)]


def test_edge_unsorted_unordered_input():
    assert merge([(10, 12), (1, 3), (2, 6), (4, 4)]) == [(1, 6), (10, 12)]


def test_edge_negative_and_float_endpoints():
    assert merge([(-2.5, 0.5), (-1.5, 2.0)]) == [(-2.5, 2.0)]


def test_edge_output_elements_are_tuples():
    result = merge([(1, 3), (2, 4)])
    assert isinstance(result, list)
    assert all(isinstance(iv, tuple) for iv in result)


def test_edge_input_not_mutated():
    original = [(3, 5), (1, 2), (2, 4)]
    snapshot = list(original)
    merge(original)
    assert original == snapshot


def test_edge_inverted_interval_rejected():
    with pytest.raises(ValueError):
        merge([(5, 2)])


def test_edge_inverted_interval_rejected_even_among_valid_ones():
    with pytest.raises(ValueError):
        merge([(1, 2), (9, 8), (3, 4)])


def test_edge_merged_output_is_disjoint_and_non_touching():
    result = merge([(1, 2), (2, 3), (3, 4), (10, 10), (9, 10), (20, 22)])
    for left, right in zip(result, result[1:]):
        assert left[1] < right[0]


# ---------- stress ----------

def test_stress_large_random_input():
    rng = random.Random(42)
    intervals = [(x, x + rng.random() * 5) for x in (rng.random() * 1000 for _ in range(200_000))]
    result = merge(intervals)
    assert all(s <= e for s, e in result)
    assert all(a[1] < b[0] for a, b in zip(result, result[1:]))
    assert result == sorted(result)


def test_stress_worst_case_no_overlap():
    intervals = [(3.0 * i, 3.0 * i + 1.0) for i in range(200_000)]
    assert len(merge(intervals)) == 200_000
