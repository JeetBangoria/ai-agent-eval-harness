import solution


def test_basic_multiplies_each_element():
    assert solution.scale([1, 2, 3], 2) == [2, 4, 6]


def test_basic_factor_one_is_identity():
    assert solution.scale([4, 5], 1) == [4, 5]


def test_edge_empty_input():
    assert solution.scale([], 10) == []


def test_edge_negative_factor():
    assert solution.scale([1, -2], -3) == [-3, 6]


def test_edge_does_not_mutate_input():
    values = [1, 2]
    solution.scale(values, 5)
    assert values == [1, 2]


def test_edge_float_factor_precision():
    assert solution.scale([0.1], 0.2) == [0.1 * 0.2]


def test_stress_large_input():
    values = list(range(200_000))
    result = solution.scale(values, 3)
    assert len(result) == 200_000
    assert result[-1] == (200_000 - 1) * 3
