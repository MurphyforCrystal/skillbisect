"""Turn past fixes in git history into tasks: old code, a prompt, and hidden tests."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from .skills import overlay_project
from .util import SkillbisectError, clean_env, git, write_json

CODE = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".go",
    ".rs",
    ".rb",
    ".java",
    ".kt",
    ".c",
    ".cc",
    ".cpp",
    ".h",
    ".hpp",
    ".cs",
    ".php",
    ".swift",
    ".scala",
    ".ex",
    ".exs",
    ".vue",
    ".svelte",
}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "testdata", "__snapshots__"}
RUNNABLE = ("test_*.py", "*_test.*", "*.test.*", "*.spec.*", "*_spec.rb", "*Test.java", "*Test.kt", "*Test.php")
IDENTITY = [
    "-c",
    "user.name=skillbisect",
    "-c",
    "user.email=skillbisect@localhost",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "core.hooksPath=/dev/null",
]
ANSI = re.compile(r"\x1b\[[0-9;]*m")
BROKEN = "tests fail even with the fix"
BACKPORT = re.compile(r"^\[[^\]]*backport[^\]]*\]\s*", re.I)
TRAILER = re.compile(r"^(co-authored-by|signed-off-by|reviewed-by|change-id|cherry[- ]picked from)\b", re.I)


@dataclass(frozen=True)
class Task:
    id: str
    commit: str
    parent: str
    subject: str
    tests: tuple[str, ...]  # test files the fix touched and that can be run
    changed: int  # source lines changed by the real fix


@dataclass
class Config:
    test: str
    setup: str = ""
    timeout: int = 600


def is_test(path: str) -> bool:
    p = Path(path)
    return bool(TEST_DIRS & set(p.parts[:-1])) or p.name == "conftest.py" or is_runnable(path)


def is_runnable(path: str) -> bool:
    p = Path(path)
    return p.suffix in CODE and any(fnmatch.fnmatchcase(p.name, g) for g in RUNNABLE)


def detect_test_command(repo: Path) -> str | None:
    if (repo / "package.json").exists():
        try:
            pkg = json.loads((repo / "package.json").read_text())
        except ValueError:
            pkg = {}
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        for name, cmd in (("vitest", "npx vitest run {files}"), ("jest", "npx jest {files}")):
            if name in deps:
                return cmd
    if (repo / "go.mod").exists():
        return "go test {dirs}"
    if any((repo / f).exists() for f in ("pyproject.toml", "setup.py", "pytest.ini", "tox.ini")):
        return "python -m pytest -q {files}"
    return None


def test_command(template: str, files: Sequence[str]) -> str:
    dirs = sorted({"./" + str(Path(f).parent) for f in files})
    return template.replace("{files}", shlex.join(files)).replace("{dirs}", shlex.join(dirs))


def allow_rule(template: str) -> str:
    """Permission rule that lets the agent run the test tool, whatever files it picks."""
    words = template.split("{")[0].split()
    while len(words) > 1 and words[-1].startswith("-"):
        words.pop()
    return f"Bash({' '.join(words)} *)"


def prompt_from(message: str) -> str:
    message = BACKPORT.sub("", message.strip())
    lines = [ln for ln in message.strip().splitlines() if not TRAILER.match(ln.strip())]
    text = re.sub(r"\s*\((?:#|gh-)\d+\)", "", "\n".join(lines))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def candidates(repo: Path, scan: int, max_lines: int, min_lines: int = 0) -> Iterator[tuple[Task, str]]:
    """Commits that changed code and runnable tests together, newest first."""
    seen: set[str] = set()
    for commit in git(repo, "rev-list", "--no-merges", f"--max-count={scan}", "HEAD").split():
        parent = git(repo, "rev-parse", "--verify", "-q", f"{commit}^", check=False).strip()
        if not parent:
            continue
        changed, source, tests = 0, 0, []
        rows = git(repo, "diff", "--numstat", "--no-renames", "-z", parent, commit).split("\0")
        for row in filter(None, rows):
            added, removed, path = row.split("\t", 2)
            if is_test(path):
                if is_runnable(path) and added not in ("0", "-"):
                    tests.append(path)
            elif Path(path).suffix in CODE and added != "-":
                source += 1
                changed += int(added) + int(removed)
        if not tests or not source or not min_lines <= changed <= max_lines:
            continue
        # A test file that the commit deleted cannot be run afterwards.
        tests = [t for t in tests if git(repo, "ls-tree", "--name-only", commit, "--", t).strip()]
        if not tests:
            continue
        message = git(repo, "log", "-1", "--format=%B", commit)
        prompt = prompt_from(message)
        subject = BACKPORT.sub("", prompt.split("\n")[0])
        if subject in seen:
            continue  # the same fix on another branch
        seen.add(subject)
        yield Task(commit[:10], commit, parent, subject[:100], tuple(tests), changed), prompt


def issue_text(repo: Path, message: str) -> str:
    """Text of the first linked GitHub issue, if gh can read it. Pull requests are skipped: they show the fix."""
    if not shutil.which("gh"):
        return ""
    for num in re.findall(r"(?:#|issues/)(\d+)", message):
        p = subprocess.run(
            ["gh", "api", f"repos/{{owner}}/{{repo}}/issues/{num}"], cwd=repo, capture_output=True, text=True
        )
        if p.returncode == 0:
            d = json.loads(p.stdout)
            if "pull_request" not in d:
                return f"{d['title']}\n\n{d.get('body') or ''}".strip()
    return ""


def export(repo: Path, commit: str, dest: Path) -> None:
    """Write a commit's files to `dest` without any history. Unlike git archive, ignores export-ignore."""
    index = dest.parent / f".{dest.name}.index"
    env = clean_env() | {"GIT_INDEX_FILE": str(index)}
    try:
        git(repo, "read-tree", commit, env=env)
        git(repo, "checkout-index", "-a", "-f", f"--prefix={dest}/", env=env)
    finally:
        index.unlink(missing_ok=True)


def shell(cmd: str, cwd: Path, timeout: int) -> tuple[bool, str]:
    """Run a command the user configured. Kills the whole process group on timeout."""
    env = clean_env() | {"PYTHONDONTWRITEBYTECODE": "1", "CI": "1", "NO_COLOR": "1"}
    p = subprocess.Popen(
        cmd,
        shell=True,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
    )
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return False, f"timed out after {timeout}s"
    except BaseException:
        os.killpg(p.pid, signal.SIGKILL)
        raise
    return p.returncode == 0, out[-4000:]


class Store:
    """Everything skillbisect keeps, in .skillbisect/ inside the repo and ignored by git."""

    def __init__(self, repo: Path):
        top = git(repo, "rev-parse", "--show-toplevel", check=False).strip()
        if not top:
            raise SkillbisectError("Run this inside the git repository you want to test on.")
        self.repo = Path(top)
        self.root = self.repo / ".skillbisect"

    def create(self) -> None:
        self.root.mkdir(exist_ok=True)
        (self.root / ".gitignore").write_text("*\n")

    @property
    def config(self) -> Config:
        f = self.root / "config.json"
        if not f.exists():
            raise SkillbisectError("No tasks here yet. Run `skillbisect pick` first.")
        return Config(**json.loads(f.read_text()))

    def save_config(self, c: Config) -> None:
        write_json(self.root / "config.json", asdict(c))

    def add(self, task: Task, prompt: str) -> None:
        d = self.root / "tasks" / task.id
        write_json(d / "task.json", asdict(task))
        (d / "prompt.md").write_text(prompt + "\n")

    def tasks(self) -> list[Task]:
        found = [json.loads(f.read_text()) for f in sorted((self.root / "tasks").glob("*/task.json"))]
        return [Task(**{**t, "tests": tuple(t["tests"])}) for t in found]

    def prompt(self, task: Task) -> str:
        return (self.root / "tasks" / task.id / "prompt.md").read_text().strip()


@contextmanager
def workspace(store: Store, task: Task, config: Config) -> Iterator[Path]:
    """A throwaway copy of the code before the fix, with a one-commit history."""
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "skillbisect"
    base.mkdir(parents=True, exist_ok=True)
    d = base / uuid.uuid4().hex[:12]
    try:
        export(store.repo, task.parent, d)
        overlay_project(store.repo, d)
        git(d, "init", "-q", "-b", "main")
        git(d, "add", "-A", "-f")
        git(d, *IDENTITY, "commit", "-q", "--allow-empty", "-m", "Initial commit")
        if config.setup:
            ok, out = shell(config.setup, d, config.timeout)
            if not ok:
                raise SkillbisectError(f"setup command failed for {task.id}:\n{out[-1500:]}")
            # Whatever setup created is not part of the agent's change.
            new = git(d, "ls-files", "--others", "--exclude-standard", "--directory").splitlines()
            with open(d / ".git/info/exclude", "a") as f:
                f.writelines(f"/{line}\n" for line in new)
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


def grade(store: Store, task: Task, config: Config, d: Path) -> tuple[bool, str]:
    """Undo any edits to existing tests, add the fix's own tests, and run them."""
    old = [f for f in git(d, "ls-tree", "-r", "-z", "--name-only", "main").split("\0") if f and is_test(f)]
    for i in range(0, len(old), 500):
        git(d, "checkout", "-q", "main", "--", *old[i : i + 500])
    names = git(store.repo, "diff", "--name-status", "--no-renames", "-z", task.parent, task.commit).split("\0")
    for status, path in zip(names[::2], names[1::2], strict=False):
        if not is_test(path):
            continue
        target = d / path
        if status == "D":
            target.unlink(missing_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        blob = subprocess.run(["git", "show", f"{task.commit}:{path}"], cwd=store.repo, capture_output=True)
        target.write_bytes(blob.stdout)
    return shell(test_command(config.test, task.tests), d, config.timeout)


def apply_real_fix(store: Store, task: Task, d: Path) -> None:
    patch = subprocess.run(
        ["git", "diff", "--binary", "--no-renames", task.parent, task.commit, "--", ".", ":(exclude).claude"],
        cwd=store.repo,
        capture_output=True,
    ).stdout
    p = subprocess.run(["git", "apply", "--whitespace=nowarn"], cwd=d, input=patch, capture_output=True)
    if p.returncode:
        raise SkillbisectError(f"could not re-apply {task.id}: {p.stderr.decode(errors='replace')[:300]}")


def why_failed(output: str) -> str:
    """The most telling line of a test log."""
    lines = [ln.strip() for ln in ANSI.sub("", output).splitlines() if ln.strip()]
    errors = [ln for ln in lines if re.match(r"(E\s+)?[\w.]*(Error|Exception)\b", ln) or "not found" in ln]
    return ((errors or lines[-1:] or ["no output"])[0])[:160]


def validate(store: Store, task: Task, config: Config) -> str | None:
    """None if the tests fail before the fix and pass after it, twice over. Otherwise the reason."""
    with workspace(store, task, config) as d:
        for _ in range(2):
            if grade(store, task, config, d)[0]:
                return "tests already pass without the fix"
    with workspace(store, task, config) as d:
        apply_real_fix(store, task, d)
        for _ in range(2):
            ok, out = grade(store, task, config, d)
            if not ok:
                return f"{BROKEN}: {why_failed(out)}"
    return None
