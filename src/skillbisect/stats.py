"""Paired statistics across tasks. The task is the unit: repeats are averaged first."""

from __future__ import annotations

import random
from dataclasses import dataclass

MIN_TASKS = 6  # an exact two-sided sign-flip test cannot go below p = 0.05 with fewer
EXACT_MAX = 20_000  # distinct sums
DRAWS = 10_000


def _null_sums(diffs: list[float]) -> dict[float, float]:
    """Weight of each possible sum of the differences when every sign is a coin flip.

    Exact while there are few distinct sums, which is always so for pass rates. Costs are all different, so
    with many tasks this switches to a fixed-seed sample.
    """
    sums = {0.0: 1.0}
    for d in diffs:
        step: dict[float, float] = {}
        for s, w in sums.items():
            for x in (round(s + d, 9), round(s - d, 9)):
                step[x] = step.get(x, 0.0) + w / 2
        sums = step
        if len(sums) > EXACT_MAX:
            break
    else:
        return sums
    rng = random.Random(0)
    drawn = [sum(d if rng.random() < 0.5 else -d for d in diffs) for _ in range(DRAWS)]
    out: dict[float, float] = {}
    for s in [sum(diffs), *drawn]:
        out[s] = out.get(s, 0.0) + 1 / (DRAWS + 1)
    return out


def p_value(diffs: list[float]) -> float:
    """Two-sided paired permutation (sign-flip) test of 'no difference'."""
    if not diffs:
        return 1.0
    observed = abs(sum(diffs)) - 1e-7
    return min(1.0, sum(w for s, w in _null_sums(diffs).items() if abs(s) >= observed))


def interval(diffs: list[float], alpha: float = 0.05) -> tuple[float, float] | None:
    """Values of the mean difference that the same test does not reject."""
    if len(diffs) < MIN_TASKS:
        return None
    mean = sum(diffs) / len(diffs)

    def edge(direction: int) -> float:
        # Shifts beyond the most extreme task are always rejected, so the edge lies in between.
        inside, outside = mean, (max(diffs) if direction > 0 else min(diffs))
        if p_value([d - outside for d in diffs]) > alpha:
            return outside
        for _ in range(12):
            mid = (inside + outside) / 2
            if p_value([d - mid for d in diffs]) > alpha:
                inside = mid
            else:
                outside = mid
        return inside

    return edge(-1), edge(1)


def pass_interval(diffs: list[float]) -> tuple[float, float] | None:
    """Interval for a difference in pass rate, widened for what a small sample can miss.

    If all n tasks come out alike, the plain interval has no width, as if the answer were certain. But up to
    1 - 0.025 ** (1 / n) of tasks could behave in the opposite way without one of them turning up here. The widened
    interval allows for that, except that it does not cross zero when the test is clear.
    """
    plain = interval(diffs)
    if plain is None:
        return None
    mean, unseen = sum(diffs) / len(diffs), 1 - 0.025 ** (1 / len(diffs))
    low = min(plain[0], (1 - unseen) * mean - unseen)
    high = max(plain[1], (1 - unseen) * mean + unseen)
    if p_value(diffs) < 0.05:
        low, high = (max(low, 0.0), high) if mean > 0 else (low, min(high, 0.0))
    return low, high


@dataclass
class Effect:
    n: int
    mean: float
    p: float
    ci: tuple[float, float] | None

    @property
    def clear(self) -> bool:
        return self.n >= MIN_TASKS and self.p < 0.05


def effect(diffs: list[float]) -> Effect:
    mean = sum(diffs) / len(diffs) if diffs else 0.0
    return Effect(len(diffs), mean, p_value(diffs), interval(diffs))
