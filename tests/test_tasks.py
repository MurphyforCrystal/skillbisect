import json

import pytest
from conftest import TEST, git

from skill_checkup import tasks
from skill_checkup.tasks import (
    Config,
    Store,
    allow_rule,
    candidates,
    detect_test_command,
    grade,
    is_runnable,
    is_test,
    prompt_from,
    validate,
    workspace,
)


def test_recognises_tests():
    for p in ("tests/a.py", "src/x.test.ts", "pkg/a_test.go", "conftest.py", "src/__tests__/a.js", "a/testdata/x.json"):
        assert is_test(p), p
    for p in ("src/latest.py", "contest.py", "src/testing_utils.py"):
        assert not is_test(p), p
    assert is_runnable("tests/test_a.py") and not is_runnable("tests/helpers.py")


def test_commands():
    assert tasks.test_command("t {files}", ["a b.py", "c.py"]) == "t 'a b.py' c.py"
    assert tasks.test_command("go test {dirs}", ["x/a_test.go", "x/b_test.go"]) == "go test ./x"
    assert allow_rule("python -m pytest -q {files}") == "Bash(python -m pytest *)"
    assert allow_rule("cargo test") == "Bash(cargo test *)"


def test_prompt_drops_trailers_and_pr_numbers():
    assert prompt_from("Fix x (#12)\n\nWhy.\n\nCo-authored-by: A <a@b>\n") == "Fix x\n\nWhy."


def test_detects_test_command(tmp_path):
    assert detect_test_command(tmp_path) is None
    (tmp_path / "package.json").write_text(json.dumps({"devDependencies": {"vitest": "1"}}))
    assert detect_test_command(tmp_path) == "npx vitest run {files}"


def test_candidates_and_validation(repo):
    store, config = Store(repo), Config(TEST)
    found = list(candidates(repo, 100, 200))
    assert len(found) == 8
    task, prompt = found[0]
    assert task.tests == ("tests/test_mod7.py",) and prompt == "Fix add in mod7\n\nIt subtracted."
    assert validate(store, task, config) is None
    assert "already pass" in validate(store, task, Config("true"))
    assert "even with the fix" in validate(store, task, Config("echo nope; false"))


def test_backports_are_not_picked_twice(repo):
    (repo / "mod7.py").write_text("def add(a, b):\n    return b + a\n")
    (repo / "tests/test_mod7.py").write_text("from mod7 import add\n\n\ndef test():\n    assert add(2, 2) == 4\n")
    git(repo, "commit", "-qam", "[Backport 1.x] Fix add in mod7 (#9)")
    found = [t.subject for t, _ in candidates(repo, 100, 200)]
    assert len(found) == 8 and found[0] == "Fix add in mod7"


def test_workspace_hides_the_answer(repo):
    store, config = Store(repo), Config(TEST, setup="mkdir deps && touch deps/x")
    (repo / ".claude/skills/now").mkdir(parents=True)
    (repo / ".claude/skills/now/SKILL.md").write_text("today's version")
    task, _ = next(candidates(repo, 100, 200))
    with workspace(store, task, config) as d:
        assert git(d, "log", "--format=%s").strip() == "Initial commit"
        assert "a - b" in (d / "mod7.py").read_text()
        assert not (d / "tests/test_mod7.py").exists()
        assert (d / "tests/test_old.py").exists()  # export-ignore must not remove files
        assert (d / ".claude/skills/now/SKILL.md").exists()
        assert (d / "deps/x").exists() and not git(d, "status", "--porcelain")
    assert not d.exists()


def test_grading_ignores_tampered_tests(repo):
    store, config = Store(repo), Config(TEST)
    task, _ = next(candidates(repo, 100, 200))
    with workspace(store, task, config) as d:
        (d / "tests/test_mod7.py").write_text("def test():\n    pass\n")
        (d / "tests/test_old.py").unlink()
        assert not grade(store, task, config, d)[0]
        assert (d / "tests/test_old.py").exists()
        (d / "mod7.py").write_text("def add(a, b):\n    return b + a\n")
        assert grade(store, task, config, d)[0]


def test_store_is_ignored_by_git(repo):
    store = Store(repo)
    store.create()
    store.save_config(Config("x"))
    assert not git(repo, "status", "--porcelain")
    with pytest.raises(FileNotFoundError):
        store.prompt(next(candidates(repo, 9, 200))[0])
