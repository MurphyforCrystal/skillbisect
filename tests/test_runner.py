import json

from skill_checkup.runner import Pair, parse_log


def log(command):
    use = {"type": "tool_use", "name": "Bash", "input": {"command": command}}
    return json.dumps({"type": "assistant", "message": {"content": [use]}})


def test_flags_runs_that_touch_the_original_repo():
    test = "/x/repo/.venv/bin/python -m pytest {files}"
    assert parse_log(log("cat /x/repo/src/a.py"), "/x/repo", test)["peeked"]
    assert not parse_log(log("/x/repo/.venv/bin/python -m pytest tests"), "/x/repo", test)["peeked"]
    assert not parse_log(log("cat /x/repo-other/a.py"), "/x/repo", test)["peeked"]


def test_denied_access_is_not_a_peek():
    use = {"type": "tool_use", "id": "1", "name": "Read", "input": {"file_path": "/x/repo/a.py"}}
    denied = {"type": "tool_result", "tool_use_id": "1", "is_error": True, "content": "no"}
    lines = [json.dumps({"type": t, "message": {"content": [b]}}) for t, b in (("assistant", use), ("user", denied))]
    assert parse_log(lines[0], "/x/repo")["peeked"]
    assert not parse_log("\n".join(lines), "/x/repo")["peeked"]


def test_survives_broken_lines():
    r = parse_log("not json\n{\n[1]", "/x")
    assert r["loaded"] is None and not r["finished"]


def test_several_results_in_one_session():
    parts = [
        {"type": "result", "num_turns": n, "total_cost_usd": c, "permission_denials": [1]} for n, c in ((9, 1), (2, 3))
    ]
    r = parse_log("\n".join(map(json.dumps, parts)), "/x")
    assert (r["turns"], r["cost"], r["denials"]) == (11, 3, 2)


def test_unknown_costs_are_not_compared():
    known, killed = {"cost": 0.1, "passed": True}, {"cost": 2.0, "passed": True, "cost_unknown": True}
    assert Pair(None, [known, killed], [known]).cost_diff == 0
    assert Pair(None, [killed], [known]).cost_diff is None
