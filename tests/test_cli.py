import json

import pytest
from conftest import TEST, add_skill

from skill_checkup.cli import main

RUN = ["--yes", "--budget", "100"]


@pytest.fixture
def ready(repo, tmp_path):
    main(["pick", "--test", TEST, "--count", "8", "-j", "4"])
    return repo, tmp_path / "config"


def last(repo):
    return json.loads((repo / ".skill-checkup/last.json").read_text())


def test_list(repo, tmp_path, capsys):
    add_skill(tmp_path / "config", "mine", "does things")
    add_skill(repo / ".claude", "ours")
    d = tmp_path / "config/skills/synced/org/cloud"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("from claude.ai")
    main(["list"])
    out = capsys.readouterr().out
    assert "mine" in out and "personal" in out and "ours" in out and "project" in out
    assert (
        "3 to test" in out
        and "acct:cloud" in out
        and "account" in out
        and "Left alone: 1" in out
        and "works, checked" in out
    )


def test_harmful_skill_is_found_and_confirmed(ready, capsys):
    repo, home = ready
    for n in "abcde":
        add_skill(home, n)
    add_skill(home, "planted", "HARMFUL")
    main(["run", *RUN])
    s = last(repo)
    assert s["verdict"] == "worse" and s["a"]["passed"] == 0 and s["b"]["passed"] == 8
    main(["bisect", *RUN])
    s = last(repo)
    assert s["suspects"] == [["planted"]] and s["b"]["passed"] == s["b"]["runs"] == 18
    assert "Confirmed: removing the suspects helps" in capsys.readouterr().out


def test_costly_skill_is_found_by_cost(ready):
    repo, home = ready
    for n in "abc":
        add_skill(home, n)
    add_skill(home, "planted", "COSTLY")
    main(["run", *RUN])
    assert last(repo)["verdict"] == "none" and last(repo)["cost"]["clear"]
    main(["bisect", *RUN])
    assert last(repo)["suspects"] == [["planted"]] and last(repo)["metric"] == "cost"


def test_harmless_skills_give_no_verdict_and_no_bisect(ready, capsys):
    repo, home = ready
    add_skill(home, "a")
    add_skill(home, "b")
    main(["run", *RUN])
    assert last(repo)["verdict"] == "none"
    assert "8 of 8 tasks ended the same way" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="nothing to track down"):
        main(["bisect", *RUN])


def test_runs_are_reused_until_a_skill_changes(ready, capsys):
    repo, home = ready
    add_skill(home, "a")
    main(["run", *RUN])
    capsys.readouterr()
    main(["run", *RUN])
    assert "Up to 0 new agent runs" in capsys.readouterr().out
    add_skill(home, "a", "edited")
    with pytest.raises(SystemExit):
        main(["run", *RUN, "--dry-run"])
    assert "Up to 8 new agent runs" in capsys.readouterr().out


def test_self_check_uses_separate_runs(ready, capsys):
    repo, home = ready
    add_skill(home, "a", "HARMFUL")
    main(["run", "--aa", *RUN])
    assert "Up to 16 new" in capsys.readouterr().out
    assert last(repo)["kind"] == "aa" and last(repo)["a"]["passed"] == 8


def test_stops_at_budget_and_keeps_finished_runs(ready):
    repo, home = ready
    add_skill(home, "a")
    with pytest.raises(SystemExit, match="Stopped at the budget"):
        main(["run", "--yes", "--cap", "0.3", "--budget", "0.5", "-j", "1"])
    records = list((repo / ".skill-checkup/runs").glob("*/*.json"))
    assert 1 <= len(records) <= 3


def test_failed_login_is_not_counted(ready, monkeypatch):
    repo, home = ready
    add_skill(home, "a")
    monkeypatch.setenv("FAKE_LOGGED_OUT", "1")
    with pytest.raises(SystemExit, match="Not logged in"):
        main(["run", *RUN])
    assert not list((repo / ".skill-checkup/runs").glob("*/*.json"))


def test_refuses_when_switching_off_does_not_work(ready, monkeypatch):
    add_skill(ready[1], "a")
    monkeypatch.setenv("FAKE_IGNORES_OFF", "1")
    with pytest.raises(SystemExit, match="does not work"):
        main(["run", *RUN])


def test_report_card_names_nothing_private(ready, tmp_path):
    add_skill(ready[1], "secret-skill")
    main(["run", *RUN])
    main(["report", "--svg", str(tmp_path / "card.svg")])
    svg = (tmp_path / "card.svg").read_text()
    assert "No difference found" in svg
    for private in ("secret-skill", "mod7", str(ready[0])):
        assert private not in svg


def test_pick_gives_up_on_a_broken_test_command(repo, capsys):
    with pytest.raises(SystemExit, match="--setup"):
        main(["pick", "--test", "echo; echo 'E   ImportError: no deps'; false", "--count", "9", "-j", "4"])
    assert "ImportError: no deps" in capsys.readouterr().out


def test_only_tests_the_chosen_skills(ready, capsys):
    repo, home = ready
    add_skill(home, "a")
    add_skill(home, "planted", "HARMFUL")
    main(["run", "--only", "a", *RUN])
    assert last(repo)["verdict"] == "none" and last(repo)["units"] == 1
    records = [json.loads(p.read_text()) for p in (repo / ".skill-checkup/runs").glob("*/*.json")]
    assert not any("planted" in r["loaded"] for r in records)
    with pytest.raises(SystemExit, match="Known: a, planted"):
        main(["run", "--only", "typo", *RUN])


def test_warns_about_plugins_that_do_not_load(repo, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_PLUGIN_ERROR", "1")
    main(["list"])
    assert "p@m does not load" in capsys.readouterr().err


def test_prompts_are_rewritten_once_and_kept(ready, capsys):
    repo, _ = ready
    main(["prompts", "--yes"])
    folder = next((repo / ".skill-checkup/tasks").iterdir())
    assert (folder / "prompt.md").read_text() == "add() subtracts.\n"
    assert (folder / "original.md").read_text().startswith("Fix add in mod")
    main(["prompts", "--yes"])
    assert "No thin prompts" in capsys.readouterr().out
