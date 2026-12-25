# Design

## Question

"I have N skills installed. Which should I keep for this repo?"

Out of scope: ranking skills in general, writing skills, security scanning, and agents other than Claude Code.

## Flow

```text
git history -> tasks -> all skills on vs all off -> verdict
                                                     | all-on is worse, or costs more
                                                     v
                                                   bisect -> suspects -> confirm on other tasks
```

## What gets switched

"Skills" means the ones you added: personal, project, claude.ai account, and plugin skills. The skills that come with Claude Code stay on in both arms, because you cannot uninstall them.

How switching behaves in Claude Code 2.1.355, found by reading the requests it sends:

| Mechanism | Effect |
|---|---|
| `skillOverrides: {"name": "off"}` through `--settings` | Removes a personal or project skill from the request |
| The same with `anthropic-skills:name` | Removes a claude.ai account skill |
| The same with `plugin:skill` | **Silently ignored** |
| `enabledPlugins: {"plugin@marketplace": false}` | Removes the whole plugin, including its hooks, agents and MCP servers |
| `--disable-slash-commands` | Also removes the skills that come with Claude Code, so it is not a fair "off" |

So a plugin is one unit, and everything else is switched skill by skill. This can change between versions, so it is checked rather than assumed:

- **Before a run,** Claude Code is started once against a fake API on localhost. That costs nothing and shows which skills load and the exact listing text sent to the model.
- **Plugins that fail to load** are reported. Project-scoped plugins are tied to one folder, so they do not load in a copy.
- **During a run,** every session announces the skills it loaded. If that does not match the arm, the command stops.

Account skills only load when logged in, so the check uses your login if there is one. Its request goes to localhost, and headers are never read.

## Tasks

A commit qualifies when it changes both source and runnable tests, and its tests fail before the change and pass after it, twice each.

The prompt is the commit message, or the linked issue with `--issues`. Either can be too vague or give the answer away, so `pick` flags thin ones. `prompts` has a model rewrite those from the fix and its tests, with instructions to describe behaviour and never the solution. Prompts written this way are clearer than most real bug reports, which makes tasks easier.

- **No history.** The parent commit is exported into a new directory with a single commit. A checkout or worktree would leave the fix readable in git objects.
- **Hidden tests.** The fix's tests are added only for grading. Existing test files are restored first, so editing tests does not help.
- **Today's skills.** `.claude/skills` and project settings come from your current checkout, not the old commit.

The original repo is still on the same disk. Runs that reach into it are flagged.

## Comparison

The task is the unit. Repeats are averaged within a task, then tasks are compared in pairs with an exact sign-flip permutation test. The interval for cost is the set of differences the same test does not reject. For pass rate it is wider: when all tasks agree, that set shrinks to a point, which would look like certainty. So it also allows for the share of opposite tasks that a sample of this size could have missed (37% for 8 tasks).

Pass rate decides the verdict. Cost is reported next to it, as a ratio. Each is tested at 5%, so expect a false alarm on one of the two somewhat more often than that.

With fewer than 6 tasks the test cannot reach p < 0.05 whatever happens, so there is no verdict.

| Verdict | Meaning |
|---|---|
| Your skills help here | More tasks pass with them on |
| Your skills hurt here | Fewer tasks pass with them on |
| No difference found | Either there is none or this run was too small to see it. The interval says how large it could be |

## Bisect

Each half is tested alone against all-off. A half is followed if it carries at least 50% of its parent's harm. Both halves can qualify, which finds several culprits. If neither does, the group is reported whole: the cause is a combination, or noise.

One third of the tasks are used for the search. The suspects are then confirmed on the other two thirds, with new runs, by comparing everything on against everything except the suspects.

Bisecting is refused unless the last `run` showed clear harm.

## Error rates

From `scripts/simulate.py`: 1,000 simulated comparisons per cell, using the real statistics and bisect code with made-up agents whose tasks vary in difficulty. No model is involved.

Chance that `run` gives a verdict on pass rate:

| tasks x reps | no real difference | skills cost 20 points | 40 points | 60 points |
|---|---|---|---|---|
| 6 x 1 | 0% | 0% | 1% | 3% |
| 12 x 1 | 1% | 6% | 26% | 64% |
| 12 x 3 | 1% | 28% | 89% | 100% |
| 24 x 1 | 2% | 23% | 76% | 98% |
| 24 x 3 | 2% | 69% | 100% | 100% |

Chance that `bisect` finds one harmful skill among 16:

| tasks x reps | harm | names exactly it | and confirms it | confirms a set without it |
|---|---|---|---|---|
| 12 x 1 | 40 points | 10% | 5% | 0% |
| 12 x 1 | 80 points | 54% | 53% | 0% |
| 12 x 3 | 40 points | 43% | 22% | 0% |
| 12 x 3 | 80 points | 91% | 88% | 0% |
| 24 x 3 | 40 points | 76% | 74% | 0% |
| 24 x 3 | 80 points | 99% | 99% | 0% |

Two consequences:

- Small comparisons miss a lot. "No difference found" on 6 tasks means very little.
- Mistakes lean toward finding nothing. Confirming a set that leaves out the real culprit was rare in every setting.

## Safety

The agent edits files and runs your tests on your machine. A copied directory is not a sandbox; use a container or VM if that matters. Runs use `acceptEdits` plus permission for the test command, never `--dangerously-skip-permissions`. Web tools and MCP servers are off in both arms.

## Known limits

- Unattended bug fixes only. Skills for design, documents or planning are not measured by tests passing.
- Nobody can type `/skill-name`, so skills count only through what Claude decides to load, and through their listing text.
- Results hold for one repo, one model, and one Claude Code version.
- Grading runs the test files the fix touched, not the whole suite.
- Finished runs are reused, so testing a second skill against the same baseline compares runs made at different times. Differences in cost can come from that. Repeat a surprising one with fresh runs before you believe it.
- A run stopped by the time limit has no reported cost. It counts towards the budget at the cap, but is left out of the cost comparison.
