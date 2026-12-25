"""Small shared helpers."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path


class SkillbisectError(Exception):
    """A problem to show the user without a traceback."""


def write_json(path: Path, data) -> None:
    """Write atomically, so an interrupted run never leaves half a record."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def clean_env() -> dict[str, str]:
    """The user's environment minus state that belongs to an enclosing git or Claude Code process."""
    drop = {
        "CLAUDECODE",
        "CLAUDE_CODE_ENTRYPOINT",
        "CLAUDE_CODE_SESSION_ID",
        "CLAUDE_CODE_CHILD_SESSION",
        "CLAUDE_CODE_SIMPLE",
        "CLAUDE_CODE_EXECPATH",
        "CLAUDE_EFFORT",
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_PREFIX",
    }
    return {k: v for k, v in os.environ.items() if k not in drop}


def git(cwd: Path, *args: str, env: dict | None = None, check: bool = True) -> str:
    p = subprocess.run(
        ["git", *args], cwd=cwd, env=env or clean_env(), capture_output=True, text=True, errors="replace"
    )
    if check and p.returncode:
        raise SkillbisectError(f"git {' '.join(args[:3])} failed: {p.stderr.strip()[:300]}")
    return p.stdout
