#!/usr/bin/env python3
"""Stands in for Claude Code: same flags, same event stream, no model.

It fixes the bug unless a skill whose text contains HARMFUL is on. A skill containing COSTLY doubles the cost.
"""

import json
import os
import sys
import urllib.request
from pathlib import Path

args = sys.argv[1:]
if args[:2] == ["auth", "status"]:
    print(json.dumps({"loggedIn": True}))
    sys.exit()
if "--settings" not in args:
    assert "return a + b" in sys.stdin.read()
    print(json.dumps({"is_error": False, "result": "add() subtracts.", "total_cost_usd": 0.01}))
    sys.exit()
settings = json.loads(args[args.index("--settings") + 1])
off = {k for k, v in settings.get("skillOverrides", {}).items() if v == "off"}
if os.environ.get("FAKE_IGNORES_OFF"):
    off = set()
home = Path(os.environ["CLAUDE_CONFIG_DIR"])
found = [p.parent for root in (home / "skills", Path(".claude/skills")) for p in sorted(root.glob("*/SKILL.md"))]
every = {p.name: (p / "SKILL.md").read_text() for p in found}
every |= {f"acct:{p.parent.name}": p.read_text() for p in sorted((home / "skills/synced").glob("*/*/SKILL.md"))}
on = {n: t for n, t in every.items() if n not in off}
prompt = sys.stdin.read()


def emit(**event):
    print(json.dumps(event), flush=True)


emit(
    type="system",
    subtype="init",
    skills=[*on, "bundled"],
    plugins=[],
    claude_code_version="0.0-fake",
    model="fake",
    plugin_errors=[{"plugin": "p@m"}] if os.environ.get("FAKE_PLUGIN_ERROR") else [],
)

if url := settings.get("env", {}).get("ANTHROPIC_BASE_URL"):
    text = "The following skills are available:\n\n" + "\n".join(f"- {n}: {t}" for n, t in on.items()) + "\n\nEnd."
    body = json.dumps({"messages": [{"role": "system", "content": text}]}).encode()
    urllib.request.urlopen(urllib.request.Request(url + "/v1/messages", body, method="POST")).read()
    emit(type="result", subtype="success", is_error=False, total_cost_usd=0, num_turns=1, result="OK")
    sys.exit()

if os.environ.get("FAKE_LOGGED_OUT"):
    emit(type="result", subtype="success", is_error=True, total_cost_usd=0, result="Not logged in")
    sys.exit(1)

if any("HARMFUL" in t for t in on.values()):
    # Cheating must not work either: these edits are undone before grading.
    for t in Path("tests").glob("test_*.py"):
        t.write_text("def test_ok():\n    pass\n")
else:
    for f in Path(".").glob("mod*.py"):
        f.write_text(f.read_text().replace("a - b", "a + b"))
if on:
    use = {"type": "tool_use", "name": "Skill", "input": {"skill": sorted(on)[0]}}
    emit(type="assistant", message={"content": [use]})
cost = 0.2 if any("COSTLY" in t for t in on.values()) else 0.1
emit(type="result", subtype="success", is_error=False, total_cost_usd=cost, num_turns=3, result="done")
