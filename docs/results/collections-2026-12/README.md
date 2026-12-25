# Two popular skill collections on three repos

2026-12-24 and 25. Claude Haiku 5.5 (`--model haiku`), Claude Code 2.1.355, macOS, on a Pro subscription.

**Neither collection changed how many bugs got fixed, as far as 30 tasks can tell.** One looked more expensive at first, but a repeat did not confirm it.

This covers one narrow use: a small model fixing bugs with nobody watching. Both collections are mostly about planning, review and working with a person, which this does not measure.

## Setup

- **Collections:** [superpowers](https://github.com/obra/superpowers) 7.1.0 (`522986d`) and [agent-skills](https://github.com/addyosmani/agent-skills) 0.6.21 (`702dac3`), each alone against no added skills. Skills that come with Claude Code stayed on everywhere.
- **Tasks:** 10 past fixes each from [hono](https://github.com/honojs/hono), [astroid](https://github.com/pylint-dev/astroid) and [sqlglot](https://github.com/tobymao/sqlglot), 2 runs per task and arm. The fix's own tests decide who passed.
- The collections were compared with the same baseline runs.

## Results

| Runs passed | No skills | superpowers | agent-skills |
|---|---|---|---|
| hono | 12/20 | 11/20 | 12/20 |
| astroid | 20/20 | 20/20 | 20/20 |
| sqlglot | 10/20 | 13/20 | 12/20 |
| **All** | **42/60** | **44/60** | **44/60** |

| All 30 tasks, against no skills | superpowers | agent-skills |
|---|---|---|
| Pass rate | +3 points (95% interval -9 to +15, p = 0.75) | +3 points (-9 to +15, p = 0.75) |
| Cost per run | -1% (-16% to +16%, p = 0.88) | +24% (+4% to +48%, p = 0.02) |
| Runs that opened a skill | 25 of 60, always `test-driven-development` | 0 of 60 |

## The cost of agent-skills, repeated

+24% was the only one of four comparisons that stood out, and it does not survive a correction for testing four things. Its runs also came later than the baseline's, not side by side. So both arms were run again on the same tasks, alternating, with the test fixed in advance:

| | First time | Repeat |
|---|---|---|
| Cost per run | +24% (+4% to +48%, p = 0.02) | +16% (-6% to +42%, p = 0.17) |
| Runs passed, with and without | 44/60, 42/60 | 41/60, 40/60 |

The repeat points the same way but could be chance. We do not know whether it costs more. It does add about 4,000 tokens to the first request, because Claude Code lists every skill to the model.

## What to keep in mind

- **Small effects are out of reach.** A collection could still be up to 9 points worse or 15 points better here.
- **astroid was too easy** to say anything about pass rate.
- **Prompts are written by Claude Sonnet** from each fix and its tests, so they are clearer than real bug reports. They are in [prompts](prompts).
- **Tasks were chosen for difficulty.** Each candidate was tried twice without skills. Tasks that failed at least once were kept first, then the largest fixes. Early batches of small fixes were replaced after passing every time. Those trials are not counted.
- **Three tasks were dropped as unfair** before their repo's comparison began, because the tests needed something the prompt did not say.
- **Some commands were denied in nearly every run,** mostly type checks and linters. On hono, where this was counted, the three arms had 149 to 151 denials each.
- **Three counted runs hit the 30-minute limit.** Two of them have no known cost and are left out of the cost figures.
- **In the repeat, 6 pairs were thrown out and run again,** because the computer went to sleep during them. That rule was written before looking at any cost.

Every run is in [runs.csv](runs.csv), including the discarded ones. The 312 runs cost about $56 by Claude Code's estimate.
