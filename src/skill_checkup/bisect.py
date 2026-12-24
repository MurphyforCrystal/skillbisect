"""Narrow a harmful set of skills down to the ones responsible."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class Found:
    suspects: list[list[str]] = field(default_factory=list)  # groups that could not be split further
    steps: list[tuple[list[str], float]] = field(default_factory=list)


def bisect(keys: list[str], harm: Callable[[frozenset[str]], float], keep: float = 0.5) -> Found:
    """`harm(on)` says how much worse the agent does with only `on` enabled than with nothing enabled.

    A half is followed when it carries at least `keep` of its parent's harm. Both halves may qualify. If neither
    does, the harm needs skills from both halves (or was noise), so the group is reported whole.
    """
    found = Found()

    def measure(group: list[str]) -> float:
        h = harm(frozenset(group))
        found.steps.append((group, h))
        return h

    def search(group: list[str], total: float) -> None:
        if len(group) == 1:
            found.suspects.append(group)
            return
        mid = len(group) // 2
        halves = [(half, measure(half)) for half in (group[:mid], group[mid:])]
        bad = [(half, h) for half, h in halves if h > 0 and h >= keep * total]
        if not bad:
            found.suspects.append(group)
        for half, h in bad:
            search(half, h)

    if keys and (total := measure(keys)) > 0:
        search(keys, total)
    return found


def max_steps(n: int) -> int:
    """Comparisons needed to isolate one culprit among n."""
    return 1 + 2 * math.ceil(math.log2(n)) if n > 1 else 1
