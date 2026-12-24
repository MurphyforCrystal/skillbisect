import shlex
import subprocess
import sys
from pathlib import Path

import pytest

# Runs each file's test(). Much faster than starting pytest hundreds of times.
RUN_TESTS = "import runpy, sys; sys.path.insert(0, '.'); [runpy.run_path(f)['test']() for f in sys.argv[1:]]"
TEST = f'{shlex.quote(sys.executable)} -c "{RUN_TESTS}" {{files}}'


def git(cwd, *args):
    ident = ["-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false"]
    return subprocess.run(["git", *ident, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def add_skill(root: Path, name: str, text: str = "harmless") -> None:
    d = root / "skills" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {text}\n---\n")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repo with eight real fixes, each with its own module and test."""
    home, r = tmp_path / "config", tmp_path / "project"
    (home / "skills").mkdir(parents=True)
    (r / "tests").mkdir(parents=True)
    git(r, "init", "-q", "-b", "main")
    for i in range(8):
        (r / f"mod{i}.py").write_text("def add(a, b):\n    return a - b\n")
    (r / "tests/conftest.py").write_text("import sys\nsys.path.insert(0, '.')\n")
    (r / "tests/test_old.py").write_text("def test_old():\n    pass\n")
    (r / ".gitattributes").write_text("tests export-ignore\n")
    git(r, "add", "-A")
    git(r, "commit", "-qm", "Start")
    for i in range(8):
        (r / f"mod{i}.py").write_text("def add(a, b):\n    return a + b\n")
        (r / f"tests/test_mod{i}.py").write_text(
            f"from mod{i} import add\n\n\ndef test():\n    assert add(1, 2) == 3\n"
        )
        git(r, "add", "-A")
        git(r, "commit", "-qm", f"Fix add in mod{i} (#{i})\n\nIt subtracted.\n\nCo-authored-by: X <x@localhost>")
    monkeypatch.chdir(r)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("SKILL_CHECKUP_CLAUDE", str(Path(__file__).parent / "fake_claude.py"))
    return r
