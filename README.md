# skillbisect

Find out which of your installed Claude Code skills to keep, using your own repo.

```text
$ skillbisect bisect
Suspects: change-protocol
Confirming on tasks the search never saw.

Confirmed: removing the suspects helps
======================================

                  passed    cost/run  time/run
all on            0/18       $0.02     78s
without suspects  17/18      $0.01     62s
```

<sub>Real output, shortened. We planted one harmful skill among 16 real ones; it was found and confirmed. <a href="https://github.com/yfeng1714/skillbisect/blob/main/docs/results/click-2026-12/README.md">Full results</a></sub>

Most similar tools test one skill at a time. If you have thirty, you want to know something else first: does the whole pile help at all? skillbisect compares **everything on** with **everything off** on bugs your repo has already fixed. If the pile does harm, it bisects to find the culprit.

## Start free

```bash
uvx --from git+https://github.com/yfeng1714/skillbisect skillbisect list
```

`list` shows what each skill adds to every request you make. It reads this from Claude Code itself, through a fake API on localhost, so it calls no model and uses no quota.

```text
                       kind      skills  listing sent with every request
some-plugin@market     plugin         7  ~1502 tokens
anthropic-skills:docs  account        1  ~257 tokens
...
Total: 16 to test, ~4301 tokens per request (estimated at 4 characters per token).
Left alone: 15 skills that come with Claude Code.
Switching off: works, checked on this machine.
```

## Run it

In a repo with tests, with Claude Code logged in:

```bash
skillbisect pick          # turn past fixes into tasks; free
skillbisect prompts       # rewrite thin prompts into proper bug reports; uses a model
skillbisect run           # all on vs all off; asks before spending
skillbisect bisect        # only if the run showed harm
skillbisect report --svg card.svg
```

These need the command installed: `uv tool install git+https://github.com/yfeng1714/skillbisect`

1. **`pick`** finds commits that changed code and tests together, and keeps those whose tests fail before the fix and pass after it. A commit message is often too thin to work from.
2. **`prompts`** turns thin ones into bug reports. A model reads the fix and its tests, and describes the behaviour without the solution. Check the result in `.skillbisect/tasks/*/prompt.md`: fair prompts matter more than anything else here.
3. **`run`** gives your agent the old code and the prompt, once with your skills and once without. The fix's own tests, which the agent never sees, decide who passed.
4. **`bisect`** switches halves of your skills on and off, then confirms the suspects on tasks it did not search with.

If your tests need more than a checkout, say how:

```bash
skillbisect pick --setup "npm ci" --test "npx vitest run {files}"
```

To test one skill or plugin instead of the whole pile, use `run --only NAME`. Plugins must be installed with `--scope user`: project-scoped ones may not load in the copies. You get a warning if so.

Runs are saved as they finish. Stop at any time and repeat the command to continue. Editing a skill reruns only what it affects.

## What we found with it

Two popular collections, [superpowers](https://github.com/obra/superpowers) and [agent-skills](https://github.com/addyosmani/agent-skills), on 30 past fixes from hono, astroid and sqlglot, with Haiku:

| | No skills | superpowers | agent-skills |
|---|---|---|---|
| Runs passed | 42/60 | 44/60 | 44/60 |
| Runs that opened a skill | | 25/60 | 0/60 |

No difference found in bugs fixed; up to 9 points worse or 15 better is still possible. agent-skills looked 24% more expensive at first, but a repeat did not confirm it. This says nothing about planning, review or bigger models. [Details, limits and every run](https://github.com/yfeng1714/skillbisect/blob/main/docs/results/collections-2026-12/README.md)

## What it costs

`run` needs 2 agent runs per task and repeat, so 24 for 12 tasks. It shows the number and the most it can cost first, and stops at `--budget` (default $10). On a subscription you spend quota instead; the dollar figures are Claude Code's estimates.

What we saw: about $0.02 and 1 minute per run with Haiku on [click](https://github.com/yfeng1714/skillbisect/blob/main/docs/results/click-2026-12/README.md), $0.04 to $0.32 on average with Haiku on [larger fixes](https://github.com/yfeng1714/skillbisect/blob/main/docs/results/collections-2026-12/README.md), and $0.23 to $0.57 with Sonnet on sqlglot.

## Can you trust it?

Tested on [click](https://github.com/yfeng1714/skillbisect/blob/main/docs/results/click-2026-12/README.md) with Haiku:

| Check | Result |
|---|---|
| Plant a harmful skill among 16 real ones | Found, and confirmed on other tasks: 0/18 passed with it, 17/18 without |
| Compare all-off with all-off | No difference found |
| Compare the 16 real ones with none | No difference found: 24/24 against 23/24. The tasks were too easy to say more |

The planted skill was an easy target, because it ruined every run.

**It misses small effects.** In simulations, 12 tasks with 1 run each noticed a 40-point drop in pass rate only 26% of the time; with `--reps 3` it was 89%. "No difference found" is not proof that your skills do nothing, so the report always shows how large the difference could still be. [All error rates](https://github.com/yfeng1714/skillbisect/blob/main/docs/DESIGN.md#error-rates)

You can check the tool on your own machine: `skillbisect run --aa` compares all-off with all-off, which should find nothing.

`report --svg` draws a card like this one, from the third check above:

<img src="https://raw.githubusercontent.com/yfeng1714/skillbisect/main/docs/img/card.svg" width="600" alt="Card: No difference found. Skills on, 24 of 24 passed. Skills off, 23 of 24 passed.">

## Limits

- Claude Code only. Used for real on macOS; on Linux only the test suite has run.
- It measures unattended bug fixing. It cannot judge skills for design, documents or planning.
- A plugin is switched as a whole, because Claude Code ignores requests to turn off a single plugin skill.
- The agent edits files and runs your tests on your machine. A copied folder is not a sandbox. Use a container if you need one.
- Raw logs stay in `.skillbisect/`, which git ignores. The SVG card contains no task, path or skill names.

[How it works, and why](https://github.com/yfeng1714/skillbisect/blob/main/docs/DESIGN.md)

## Related work

- [placebo](https://github.com/liebesleid1905/placebo) and [placebo](https://github.com/saakshigupta2002/placebo) (two separate projects) run controlled trials of one skill on your repo. Use these when you already know which skill you doubt.
- [agent-eval-loop](https://github.com/relai-ai/agent-eval-loop) builds full evals from your merged PRs, and can compare your agent with and without a skill. Its authors [tested six popular collections](https://relai.ai/blog/1-2m-github-stars-6-skills-most-made-claude-code-codex-and-antigravity-worse) on four agents, a larger study than ours.
- [skill-placebo](https://github.com/simonether/skill-placebo) benchmarks popular skills against neutral text of the same length.
- [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals) compares a plugin with no plugin on cases you write.

## Development

```bash
uv sync
uv run pytest -n auto
```

The tests use a stand-in for Claude Code, so they need no login. No runtime dependencies. MIT license.
