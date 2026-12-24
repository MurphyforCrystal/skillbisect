"""How often does skill-checkup get it wrong? Simulated agents, real statistics and bisect code. No model calls.

    uv run python scripts/simulate.py

Each simulated task has its own chance of being solved, drawn from Beta(2, 1): most are easy, some are hard.
"""

import random
import sys

from skill_checkup.bisect import bisect
from skill_checkup.stats import MIN_TASKS, p_value

TRIALS = int(sys.argv[1]) if len(sys.argv) > 1 else 400


def solve(rng, p, reps):
    return sum(rng.random() < p for _ in range(reps)) / reps


def verdicts(tasks, reps, drop):
    """Share of comparisons that end in a verdict when skills lower every pass chance by `drop`."""
    hits = 0
    for t in range(TRIALS):
        rng = random.Random(f"{t}-{tasks}-{reps}-{drop}")
        base = [rng.betavariate(2, 1) for _ in range(tasks)]
        hits += p_value([solve(rng, max(0, p - drop), reps) - solve(rng, p, reps) for p in base]) < 0.05
    return hits / TRIALS


def search(tasks, reps, drop, skills=16):
    """Share of bisects that name exactly the one planted skill, before and after confirmation."""
    named = confirmed = wrong = 0
    for t in range(TRIALS):
        rng = random.Random(f"b{t}-{tasks}-{reps}-{drop}")
        base = [rng.betavariate(2, 1) for _ in range(tasks)]
        cut = max(MIN_TASKS, tasks * 2 // 3)
        fresh, look = base[:cut], base[cut:]
        keys = [str(i) for i in range(skills)]
        off = [solve(rng, p, reps) for p in look]

        def harm(on, off=off, look=look, rng=rng):
            d = drop if "3" in on else 0
            return sum(o - solve(rng, max(0, p - d), reps) for o, p in zip(off, look, strict=True)) / len(look)

        suspects = {k for g in bisect(keys, harm).suspects for k in g}
        if not suspects or len(suspects) == skills:
            continue
        left = 0 if "3" in suspects else drop
        many = max(reps, 3)
        diffs = [solve(rng, max(0, p - drop), many) - solve(rng, max(0, p - left), many) for p in fresh]
        ok = p_value(diffs) < 0.05 and sum(diffs) < 0
        named += suspects == {"3"}
        confirmed += ok and suspects == {"3"}
        wrong += ok and "3" not in suspects
    return named / TRIALS, confirmed / TRIALS, wrong / TRIALS


if __name__ == "__main__":
    print(f"{TRIALS} simulated checkups per cell\n")
    print("Chance that `run` gives a verdict on pass rate\n")
    print("| tasks x reps | no real difference | skills cost 20 points | 40 points | 60 points |")
    print("|---|---|---|---|---|")
    for tasks, reps in ((6, 1), (12, 1), (12, 3), (24, 1), (24, 3)):
        cells = " | ".join(f"{verdicts(tasks, reps, d):.0%}" for d in (0, 0.2, 0.4, 0.6))
        print(f"| {tasks} x {reps} | {cells} |")
    print("\nChance that `bisect` finds one harmful skill among 16\n")
    print("| tasks x reps | harm | names exactly it | and confirms it | confirms a set without it |")
    print("|---|---|---|---|---|")
    for tasks, reps in ((12, 1), (12, 3), (24, 3)):
        for drop in (0.4, 0.8):
            a, b, c = search(tasks, reps, drop)
            print(f"| {tasks} x {reps} | {drop * 100:.0f} points | {a:.0%} | {b:.0%} | {c:.0%} |")
