import pytest

from skill_checkup.stats import effect, interval, p_value, pass_interval


def test_p_value_matches_hand_count():
    assert p_value([1, 1, 1]) == 2 / 8  # only +++ and --- are as extreme
    assert p_value([1] * 6) == 2 / 64
    assert p_value([0, 0, 0]) == 1
    assert p_value([]) == 1


def test_five_tasks_can_never_be_clear():
    assert not effect([1.0] * 5).clear
    assert effect([1.0] * 6).clear


def test_interval_agrees_with_test():
    diffs = [0.1, 0.4, 0.2, 0.3, 0.5, 0.2, 0.1, 0.35]
    low, high = interval(diffs)
    assert 0 < low < sum(diffs) / 8 < high
    assert p_value(diffs) < 0.05
    low, high = interval([1, -1, 0, 0, 1, -1])
    assert low < 0 < high
    assert interval([1, 2, 3]) is None


def test_large_samples_use_a_repeatable_draw():
    diffs = [0.2, -0.1] * 10
    assert p_value(diffs) == p_value(diffs)
    assert p_value(diffs) == pytest.approx(0.15, abs=0.1)


def test_pass_interval_is_not_certain_when_every_task_agrees():
    low, high = pass_interval([0.0] * 8)
    assert low == pytest.approx(-0.37, abs=0.01) and high == -low
    low, high = pass_interval([-1.0] * 8)
    assert low == -1 and -0.3 < high < 0
    assert pass_interval([0.0] * 100)[1] < 0.04
    assert pass_interval([0.0] * 5) is None
