"""Run Claude Code on tasks and keep one record per run."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import signal
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

from .skills import Unit, check_loaded, settings_for
from .tasks import Config, Store, Task, allow_rule, grade, workspace
from .util import SkillbisectError, clean_env, git, write_json

SUFFIX = (
    "\n\nYou are running unattended: nobody can answer questions, so make reasonable choices and finish the "
    "change. Do not commit. Tests in this repo run with: {test}\n"
)
CAPPED = {"error_max_budget_usd", "error_max_turns"}


@dataclass(frozen=True)
class Job:
    task: Task
    on: frozenset[str]
    rep: int


@dataclass
class Runner:
    store: Store
    config: Config
    claude: str
    version: str
    units: list[Unit]
    model: str = "sonnet"
    cap: float = 1.0
    budget: float = 10.0
    jobs: int = 2
    timeout: int = 1200
    allow: list[str] = field(default_factory=list)
    say: callable = print

    def __post_init__(self):
        self._lock = threading.Lock()
        self._procs: set[subprocess.Popen] = set()
        self._stop = threading.Event()
        self._reserved = 0.0
        self.spent = 0.0  # this command only

    def arm(self, on: frozenset[str]) -> str:
        """Identifies everything that could change the result besides the task. Editing a skill changes it."""
        parts = [
            sorted((u.key, u.digest) for u in self.units if u.key in on),
            self.model,
            self.version,
            self.config.test,
            self.config.setup,
            sorted(self.allow),
            self.cap,
            self.timeout,
        ]
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:12]

    def path(self, job: Job) -> Path:
        prompt = hashlib.sha256(self.store.prompt(job.task).encode()).hexdigest()[:6]
        return self.store.root / "runs" / self.arm(job.on) / f"{job.task.id}-{prompt}.{job.rep}.json"

    def record(self, job: Job) -> dict | None:
        p = self.path(job)
        return json.loads(p.read_text()) if p.exists() else None

    def missing(self, jobs: list[Job]) -> list[Job]:
        return [j for j in dict.fromkeys(jobs) if not self.path(j).exists()]

    def run(self, jobs: list[Job]) -> None:
        """Run whatever is not on disk yet. Safe to interrupt and repeat."""
        todo = self.missing(jobs)
        if not todo:
            return
        done = 0
        with ThreadPoolExecutor(self.jobs) as pool:
            futures = {pool.submit(self._one, j): j for j in todo}
            try:
                for f in as_completed(futures):
                    r, j = f.result(), futures[f]
                    done += 1
                    on = len(j.on)
                    self.say(
                        f"  [{done}/{len(todo)}] {j.task.id} with {on}/{len(self.units)} on: "
                        f"{'pass' if r['passed'] else 'FAIL'}  ${r['cost']:.2f}  {r['seconds']}s"
                        + (f"  used {', '.join(r['skills_used'])}" if r["skills_used"] else "")
                    )
            except BaseException:
                self._stop.set()
                for f in futures:
                    f.cancel()
                with self._lock:
                    for p in self._procs:
                        _kill(p)
                raise

    def _one(self, job: Job) -> dict:
        with self._lock:
            if self._stop.is_set():
                raise SkillbisectError("stopped")
            if self.spent + self._reserved + self.cap > self.budget + 1e-9:
                raise SkillbisectError(
                    f"Stopped at the budget: ${self.spent:.2f} spent, and one more run could cost ${self.cap:.2f} "
                    f"(limit ${self.budget:.2f}). Finished runs are saved; rerun with a higher --budget to continue."
                )
            self._reserved += self.cap
        cost = 0.0
        try:
            with workspace(self.store, job.task, self.config) as d:
                log = self.path(job).with_suffix(".jsonl")
                log.parent.mkdir(parents=True, exist_ok=True)
                r = self._launch(job, d, log)
                # A killed run reports no cost. Charge the budget the most it could have been, but do not compare it.
                r["cost_unknown"] = r["cost"] is None
                cost = r["cost"] = self.cap if r["cost_unknown"] else r["cost"]
                git(d, "add", "-A")
                log.with_suffix(".diff").write_text(git(d, "diff", "--cached", "main"))
                r["passed"], out = grade(self.store, job.task, self.config, d)
                r["test_output"] = out[-1500:]
            r |= {"task": job.task.id, "rep": job.rep, "on": sorted(job.on)}
            write_json(self.path(job), r)
            return r
        finally:
            with self._lock:
                self._reserved -= self.cap
                self.spent += cost

    def command(self, on: frozenset[str]) -> list[str]:
        return [
            self.claude, "-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence",
            "--strict-mcp-config", "--model", self.model, "--max-budget-usd", str(self.cap),
            "--permission-mode", "acceptEdits", "--settings", json.dumps(settings_for(self.units, on)),
            "--disallowedTools", "WebFetch", "WebSearch",
            "--allowedTools", "Skill", allow_rule(self.config.test), *self.allow,
        ]  # fmt: skip

    def _launch(self, job: Job, cwd: Path, log: Path) -> dict:
        prompt = self.store.prompt(job.task) + SUFFIX.format(test=self.config.test)
        env = clean_env() | {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}  # nothing carries over between runs
        start, timed_out = time.time(), False
        with open(log, "w") as out, open(log.with_suffix(".err"), "w") as err:
            p = subprocess.Popen(
                self.command(job.on),
                cwd=cwd,
                env=env,
                stdin=subprocess.PIPE,
                stdout=out,
                stderr=err,
                text=True,
                start_new_session=True,
            )
            with self._lock:
                self._procs.add(p)
            try:
                p.communicate(prompt, timeout=self.timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill(p)
                p.wait()
            finally:
                with self._lock:
                    self._procs.discard(p)
        r = parse_log(log.read_text(errors="replace"), str(self.store.repo), self.config.test)
        r |= {"seconds": round(time.time() - start), "timed_out": timed_out}
        if self._stop.is_set():
            raise SkillbisectError("stopped")
        if r["loaded"] is not None and (problem := check_loaded(self.units, job.on, r["loaded"])):
            raise SkillbisectError(f"Skill switching failed, so this comparison would be meaningless: {problem}")
        if not timed_out and (not r["finished"] or (r["error"] and r["subtype"] not in CAPPED)):
            why = r["result"] or log.with_suffix(".err").read_text()[:300] or "no result"
            raise SkillbisectError(
                f"Claude Code did not complete a run, so it was not counted: {why.strip()}\n"
                "Finished runs are saved; run the same command again to continue."
            )
        return r


def _kill(p: subprocess.Popen) -> None:
    try:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # already gone; macOS reports a finished group as "not permitted"


def parse_log(text: str, repo: str, test: str = "") -> dict:
    known = [w for w in test.split() if repo in w]  # such as a virtualenv kept inside the repo
    init, result, used, turns, denials = None, {}, [], 0, 0
    peeks: set[str] = set()
    for line in text.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        if e.get("type") == "system" and e.get("subtype") == "init" and init is None:
            init = e
        elif e.get("type") == "result":
            # A session that waits for a background command reports more than once. Its cost is a running total.
            result = e
            turns += e.get("num_turns") or 0
            denials += len(e.get("permission_denials") or [])
        message = e.get("message")
        blocks = message.get("content") if isinstance(message, dict) else None
        for b in blocks if isinstance(blocks, list) else []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use":
                args = b.get("input") or {}
                if b.get("name") == "Skill":
                    used.append(str(args.get("skill", "?")))
                # The original repo holds the answer. Reading it would spoil the run.
                seen = json.dumps(args, ensure_ascii=False)
                for w in known:
                    seen = seen.replace(w, "")
                if re.search(re.escape(repo) + r"(?![\w-])", seen):
                    peeks.add(b.get("id", ""))
            elif b.get("type") == "tool_result" and b.get("is_error"):
                peeks.discard(b.get("tool_use_id", ""))  # denied or failed, so nothing was read
    names = None
    if init is not None:
        names = [s if isinstance(s, str) else s.get("name") for s in init.get("skills") or []]
    return {
        "loaded": names,
        "model": (init or {}).get("model"),
        "skills_used": sorted(set(used)),
        "peeked": bool(peeks),
        "finished": bool(result),
        "error": bool(result.get("is_error")),
        "subtype": result.get("subtype"),
        "cost": result.get("total_cost_usd"),
        "turns": turns,
        "denials": denials,
        "result": str(result.get("result") or "")[:500],
    }


@dataclass
class Pair:
    """One task, both arms, averaged over repeats."""

    task: Task
    a: list[dict]
    b: list[dict]

    @property
    def pass_diff(self) -> float:
        return _mean(r["passed"] for r in self.a) - _mean(r["passed"] for r in self.b)

    @property
    def cost_diff(self) -> float | None:
        """Log ratio, so that 2x and 0.5x are equally far from no change. None if an arm has no known cost."""
        a, b = mean_cost(self.a), mean_cost(self.b)
        return None if a is None or b is None else math.log(max(a, 1e-4) / max(b, 1e-4))


def mean_cost(runs: list[dict]) -> float | None:
    known = [r["cost"] for r in runs if not r.get("cost_unknown")]
    return _mean(known) if known else None


def _mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs)


def paired_jobs(tasks: list[Task], a: frozenset, b: frozenset, reps_a: range, reps_b: range) -> list[Job]:
    """Keep the two arms of a task next to each other and alternate which goes first."""
    out = []
    for r, (ra, rb) in enumerate(zip(reps_a, reps_b, strict=True)):
        for i, t in enumerate(tasks):
            pair = [Job(t, a, ra), Job(t, b, rb)]
            out += pair if (i + r) % 2 == 0 else pair[::-1]
    return out


def compare(runner: Runner, tasks: list[Task], a: frozenset, b: frozenset, reps_a: range, reps_b: range) -> list[Pair]:
    runner.run(paired_jobs(tasks, a, b, reps_a, reps_b))
    return [
        Pair(t, [runner.record(Job(t, a, r)) for r in reps_a], [runner.record(Job(t, b, r)) for r in reps_b])
        for t in tasks
    ]
