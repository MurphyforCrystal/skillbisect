from skill_checkup.bisect import bisect, max_steps

KEYS = list("abcdefgh")


def test_finds_one_culprit_within_the_planned_steps():
    for bad in KEYS:
        found = bisect(KEYS, lambda on, bad=bad: float(bad in on))
        assert found.suspects == [[bad]]
        assert len(found.steps) == max_steps(8) == 7


def test_finds_two_culprits_in_different_halves():
    assert bisect(KEYS, lambda on: 0.5 * len(on & {"b", "g"})).suspects == [["b"], ["g"]]


def test_reports_a_combination_whole():
    assert bisect(KEYS, lambda on: float({"a", "h"} <= on)).suspects == [KEYS]
    assert bisect(KEYS, lambda on: float({"a", "d"} <= on)).suspects == [list("abcd")]


def test_no_harm_means_no_suspects():
    assert bisect(KEYS, lambda on: 0.0).suspects == []
    assert bisect(KEYS, lambda on: -1.0).suspects == []
