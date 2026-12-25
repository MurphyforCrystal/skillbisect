"""Discover installed skills and prove that switching them off works.

Claude Code itself is the source of truth. We start it against a fake API on localhost, which costs nothing,
then read which skills it announces and what it would have sent. A login is used if there is one, because
skills from a claude.ai account only load with it. Without a login a dummy key is enough.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .util import SkillbisectError, clean_env, git

OVERLAY = ("skills", "settings.json", "settings.local.json")


@dataclass
class Unit:
    """The smallest thing we can switch: one skill, or one whole plugin."""

    key: str  # skill name, or plugin@marketplace
    kind: str  # personal | project | account | plugin
    skills: list[str]
    digest: str
    chars: int = 0  # listing text sent with every request
    hidden: list[str] = field(default_factory=list)  # installed, but the model is never told about them


def settings_for(units: list[Unit], on: frozenset[str]) -> dict:
    """Settings that leave only `on` enabled. Bundled skills are never touched.

    skillOverrides is silently ignored for plugin skills, so plugins are switched as a whole.
    """
    off = [u for u in units if u.key not in on]
    out: dict = {}
    if skills := {u.key: "off" for u in off if u.kind != "plugin"}:
        out["skillOverrides"] = skills
    if plugins := {u.key: False for u in off if u.kind == "plugin"}:
        out["enabledPlugins"] = plugins
    return out


def check_loaded(units: list[Unit], on: frozenset[str], loaded: list[str]) -> str | None:
    """Compare what Claude Code announced with what this arm asked for."""
    have = set(loaded)
    for u in units:
        if u.key in on and (missing := set(u.skills) - have):
            return f"{sorted(missing)} should be on but did not load"
        if u.key not in on and (extra := set(u.skills) & have):
            return f"{sorted(extra)} should be off but loaded"
    return None


def digest(path: Path) -> str:
    """Fingerprint of a skill or plugin folder, so that edits invalidate old runs."""
    skip = {".git", ".in_use"}  # Claude Code drops a file named after its process into a plugin's .in_use
    h = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        rel = p.relative_to(path)
        if p.is_file() and not skip & set(rel.parts):
            h.update(str(rel).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:16]


def find_claude(explicit: str | None = None) -> str:
    name = explicit or os.environ.get("SKILLBISECT_CLAUDE") or "claude"
    path = shutil.which(name)
    if not path:
        raise SkillbisectError(f"Claude Code not found ({name}). Install it, or pass --claude /path/to/claude")
    return path


def logged_in(claude: str) -> bool:
    p = subprocess.run([claude, "auth", "status"], env=clean_env(), capture_output=True, text=True, timeout=60)
    try:
        return bool(json.loads(p.stdout).get("loggedIn"))
    except (ValueError, AttributeError):
        return False


def overlay_project(repo: Path, dest: Path) -> None:
    """Give a workspace the project skills and settings you have today, not those of an old commit."""
    src, dst = repo / ".claude", dest / ".claude"
    if (dst / "skills").exists():
        shutil.rmtree(dst / "skills")
    for name in OVERLAY:
        if (src / name).is_dir():
            shutil.copytree(src / name, dst / name)
        elif (src / name).is_file():
            dst.mkdir(exist_ok=True)
            shutil.copy2(src / name, dst / name)
        elif (dst / name).is_file():
            (dst / name).unlink()


class _FakeAPI(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        # Only the body is kept. Headers may carry credentials and are never read into anything.
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        self.server.bodies.append(body)
        message = {
            "id": "msg_probe",
            "type": "message",
            "role": "assistant",
            "model": body.get("model", "probe"),
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
        events = [
            ("message_start", {"message": message}),
            ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
            ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": "OK"}}),
            ("content_block_stop", {"index": 0}),
            ("message_delta", {"delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 1}}),
            ("message_stop", {}),
        ]
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("connection", "close")
        self.end_headers()
        for name, data in events:
            self.wfile.write(f"event: {name}\ndata: {json.dumps({'type': name, **data})}\n\n".encode())


def _texts(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for x in node:
            yield from _texts(x)
    elif isinstance(node, dict):
        for k in ("content", "text"):
            if k in node:
                yield from _texts(node[k])


def listing(bodies: list[dict], names: list[str]) -> dict[str, str]:
    """The line each skill gets in the request, keyed by skill name."""
    for body in bodies:
        for text in _texts([body.get("system"), body.get("messages")]):
            start = text.find("The following skills are available")
            if start < 0:
                continue
            text = text[start:]
            marks = []
            for n in names:
                if m := re.search(rf"^- {re.escape(n)}(?=:|\s| \(|$)", text, re.M):
                    marks.append((m.start(), n))
            marks.sort()
            out = {}
            for i, (pos, n) in enumerate(marks):
                if i + 1 < len(marks):
                    end = marks[i + 1][0]
                else:
                    blank = text.find("\n\n", pos)
                    end = blank if blank > 0 else len(text)
                out[n] = text[pos:end].strip()
            return out
    return {}


def probe(claude: str, repo: Path, settings: dict | None = None, model: str = "sonnet") -> dict:
    """Start Claude Code once against a local fake API. Returns its init event and the skill listing."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeAPI)
    server.bodies = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    # These win over the user's own settings, so nothing leaves this machine.
    fake = {"ANTHROPIC_BASE_URL": url} | {f"CLAUDE_CODE_USE_{p}": "0" for p in ("BEDROCK", "VERTEX", "FOUNDRY")}
    if not logged_in(claude):
        fake["ANTHROPIC_API_KEY"] = "skillbisect-dummy-key"
    env = clean_env() | fake | {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
    with tempfile.TemporaryDirectory(prefix="skillbisect-") as tmp:
        cwd = Path(tmp).resolve()
        git(cwd, "init", "-q")
        overlay_project(repo, cwd)
        cmd = [
            claude,
            "-p",
            "--output-format",
            "stream-json",
            "--verbose",
            "--no-session-persistence",
            "--strict-mcp-config",
            "--model",
            model,
            "--settings",
            json.dumps({**(settings or {}), "env": fake}),
        ]
        try:
            p = subprocess.run(cmd, cwd=cwd, env=env, input="Reply OK.", capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            raise SkillbisectError("Claude Code did not answer the local probe within 2 minutes") from None
        finally:
            server.shutdown()
            server.server_close()
    init = {}
    for line in p.stdout.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") == "system" and e.get("subtype") == "init":
            init = e
            break
    if "skills" not in init:
        raise SkillbisectError(f"Claude Code did not report its skills. {(p.stderr or p.stdout).strip()[:300]}")
    names = [s if isinstance(s, str) else s.get("name", "") for s in init["skills"]]
    return {
        "init": init,
        "skills": names,
        "listing": listing(server.bodies, names),
        "version": init.get("claude_code_version", "?"),
    }


def config_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def discover(repo: Path, result: dict) -> tuple[list[Unit], list[str]]:
    """Split the loaded skills into units we can switch and bundled ones we leave alone."""
    units: dict[str, Unit] = {}
    bundled: list[str] = []
    plugins = {p["name"]: p for p in result["init"].get("plugins") or [] if isinstance(p, dict)}
    for name in result["skills"]:
        prefix = name.split(":", 1)[0] if ":" in name else None
        project, personal = repo / ".claude/skills" / name, config_dir() / "skills" / name
        if prefix in plugins and plugins[prefix].get("path") != "builtin":
            p = plugins[prefix]
            key, kind, where = p.get("source") or prefix, "plugin", Path(p["path"])
        elif prefix and prefix not in plugins:
            # Synced from claude.ai, such as anthropic-skills:pdf. Overrides work on the full name.
            synced = sorted((config_dir() / "skills/synced").glob(f"*/{name.split(':', 1)[1]}"))
            key, kind, where = name, "account", synced[0] if synced else Path("/nonexistent")
        elif prefix is None and personal.is_dir():
            key, kind, where = name, "personal", personal
        elif prefix is None and project.is_dir():
            key, kind, where = name, "project", project
        else:
            bundled.append(name)
            continue
        u = units.setdefault(key, Unit(key, kind, [], ""))
        u.digest = u.digest or digest(where)
        u.skills.append(name)
        if text := result["listing"].get(name):
            u.chars += len(text)
        else:
            u.hidden.append(name)
    return sorted(units.values(), key=lambda u: (-u.chars, u.key)), bundled
