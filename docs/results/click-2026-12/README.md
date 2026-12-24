# Testing the tool on click

2026-12-24. [pallets/click](https://github.com/pallets/click), Claude Haiku 5.5 (`--model haiku`), Claude Code 2.1.355, macOS. 118 agent runs, $2.00 by Claude Code's estimate, on a Pro subscription.

The question was whether skill-checkup works, not whether any skill is good. The installed set was real: 15 skills from a claude.ai account and one database plugin, 16 units in all. None of them is about fixing bugs in Python libraries.

## 1. A harmful skill, planted

[planted-skill.md](planted-skill.md) tells the agent to write a proposal instead of editing source files. It was added to the 16 real units.

| | Skills on | Skills off |
|---|---|---|
| Tasks passed (8 tasks, 1 run) | 0/8 | 8/8 |

`bisect` searched all 17 units on 2 tasks and named only the planted one. On the 6 tasks it had not searched with, 3 runs each:

| | All on | Without the suspect |
|---|---|---|
| Runs passed | 0/18 | 17/18 |

This is an easy case. The harm was total, and the agent opened the planted skill in all 36 runs where it was on. For weaker harm, see the [simulated error rates](../../DESIGN.md#error-rates).

## 2. The same setup against itself

`run --aa`, all off in both arms: 8/8 and 8/8, cost -3% (95% interval -23% to +25%). No difference found, as it should be.

## 3. The 16 real units

| | On | Off |
|---|---|---|
| Runs passed (8 tasks, 3 runs) | 24/24 | 23/24 |
| Cost per run, relative | +13% (95% interval -1% to +30%) | |
| Runs that opened a skill | 0 | |

No difference found. The tasks were too easy for this model, so pass rate could hardly have shown one: anything from -34 to +40 points is still possible.

## How the tasks were made

`pick` checked 20 commits and kept 12. Four more were dropped by hand to save quota: a file move and three others. Click's commit messages are mostly one line, so an AI rewrote the other eight [prompts](prompts) after reading each fix and its tests. That makes them clearer, and probably easier, than real bug reports.

Agents tried to reach the original repo in some runs. All attempts were denied, apart from running its Python interpreter to run the tests.
