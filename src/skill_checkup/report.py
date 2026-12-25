"""Turn finished comparisons into a verdict, a text report, and a shareable card."""

from __future__ import annotations

import math
from collections import Counter
from html import escape

from .runner import Pair, mean_cost
from .stats import MIN_TASKS, effect, pass_interval

LABELS = {
    "better": "Your skills help here",
    "worse": "Your skills hurt here",
    "none": "No difference found",
    "few": "Too few tasks for a verdict",
}


def summarize(pairs: list[Pair], a: str, b: str, meta: dict) -> dict:
    """`a` and `b` name the arms. Positive differences mean `a` passed more, or cost more."""
    passed, cost = effect([p.pass_diff for p in pairs]), effect([p.cost_diff for p in pairs if p.cost_diff is not None])
    if len(pairs) < MIN_TASKS:
        verdict = "few"
    elif passed.clear:
        verdict = "better" if passed.mean > 0 else "worse"
    else:
        verdict = "none"

    def side(name: str, runs: list[dict]) -> dict:
        return {
            "name": name,
            "runs": len(runs),
            "passed": sum(r["passed"] for r in runs),
            "cost": mean_cost(runs) or 0.0,
            "seconds": sum(r["seconds"] for r in runs) / len(runs),
            "used": dict(Counter(s for r in runs for s in r["skills_used"]).most_common()),
        }

    wide = pass_interval([p.pass_diff for p in pairs])
    everything = [r for p in pairs for r in (*p.a, *p.b)]
    ours = set(meta.pop("ours", ()))
    others = {frozenset(set(r["loaded"] or ()) - ours) for r in everything}
    return meta | {
        "verdict": verdict,
        "tasks": len(pairs),
        "a": side(a, [r for p in pairs for r in p.a]),
        "b": side(b, [r for p in pairs for r in p.b]),
        "pass": {"mean": passed.mean, "p": passed.p, "ci": wide, "clear": passed.clear},
        "cost": {"mean": cost.mean, "p": cost.p, "ci": cost.ci, "clear": cost.clear},
        "timeouts": sum(r["timed_out"] for r in everything),
        "capped": sum(r["subtype"] == "error_max_budget_usd" for r in everything),
        "peeked": sum(r["peeked"] for r in everything),
        "uneven": len(others) > 1,
        "same": sum(len({r["passed"] for r in (*p.a, *p.b)}) == 1 for p in pairs),
        "rows": [
            {"task": p.task.id, "subject": p.task.subject,
             "a": f"{sum(r['passed'] for r in p.a)}/{len(p.a)}", "b": f"{sum(r['passed'] for r in p.b)}/{len(p.b)}",
             "cost_a": mean_cost(p.a), "cost_b": mean_cost(p.b)}
            for p in pairs
        ],
    }  # fmt: skip


def points(x: float) -> str:
    return f"{100 * x:+.0f}"


def percent(log_ratio: float) -> str:
    return f"{100 * (math.exp(log_ratio) - 1):+.0f}%"


def _usd(x: float | None) -> str:
    return "     ?" if x is None else f"${x:>5.2f}"


def _range(ci, fmt) -> str:
    return f"95% interval {fmt(ci[0])} to {fmt(ci[1])}" if ci else "no interval below 6 tasks"


def headline(s: dict) -> str:
    if s["kind"] == "aa":
        clear = s["pass"]["clear"] or s["cost"]["clear"]
        return "Self-check: identical arms looked different" if clear else "Self-check: identical arms look the same"
    if s["kind"] == "confirm":
        if s["verdict"] == "few":
            return LABELS["few"]
        clear, worse = s[s["metric"]]["clear"], s[s["metric"]]["mean"] * (1 if s["metric"] == "cost" else -1) > 0
        return "Confirmed: removing the suspects helps" if clear and worse else "Not confirmed on fresh tasks"
    return LABELS[s["verdict"]]


def advice(s: dict) -> str:
    if s["kind"] == "aa":
        if s["pass"]["clear"] or s["cost"]["clear"]:
            return "Both arms ran the same setup, so this is a false alarm. It happens about 1 time in 20 per metric."
        return "Both arms ran the same setup and no difference was found, as it should be."
    if s["kind"] == "confirm":
        return "Compared: everything on, against everything except the suspects."
    if s["verdict"] == "few":
        return f"At least {MIN_TASKS} tasks are needed before chance can be ruled out. Pick more tasks."
    if s["verdict"] == "worse":
        return "Run `skill-checkup bisect` to find out which ones."
    if s["verdict"] == "better":
        return "Keep them. This says nothing about which ones do the work."
    more = "They do cost more: try `skill-checkup bisect --metric cost`. " if (
        s["cost"]["clear"] and s["cost"]["mean"] > 0) else ""  # fmt: skip
    return more + "This is not proof of no effect: anything inside the interval is still possible."


def text(s: dict) -> str:
    a, b = s["a"], s["b"]
    wide = max(len(a["name"]), len(b["name"]), 8)
    out = [headline(s), "=" * len(headline(s)), ""]
    out.append(f"{'':{wide}}  passed    cost/run  time/run")
    for x in (a, b):
        out.append(f"{x['name']:{wide}}  {x['passed']}/{x['runs']:<7} ${x['cost']:<8.2f} {x['seconds']:.0f}s")
    out += [
        "",
        f"Pass rate  {points(s['pass']['mean'])} points  ({_range(s['pass']['ci'], points)}, p = {s['pass']['p']:.3f})",
        f"Cost       {percent(s['cost']['mean'])}  ({_range(s['cost']['ci'], percent)}, p = {s['cost']['p']:.3f})",
        "",
        advice(s),
    ]
    if s["kind"] == "run":
        used = ", ".join(f"{k} ({v})" for k, v in a["used"].items()) or "none"
        out.append(f"Skills opened, by number of runs: {used}")
    for key, note in (
        ("timeouts", "timed out; they count as they ended, but not towards cost"),
        ("capped", "hit the per-run cost cap"),
        ("peeked", "reached into the original repo and may have seen the fix; check their logs"),
    ):
        if s[key]:
            out.append(f"Note: {s[key]} run(s) {note}.")
    if s["kind"] == "run" and s["same"] >= 0.8 * s["tasks"] and s["verdict"] in ("none", "few"):
        out.append(
            f"Note: {s['same']} of {s['tasks']} tasks ended the same way in every run. They are too easy or too "
            "hard to show a difference in pass rate. Other tasks would tell you more."
        )
    if s["uneven"]:
        out.append("Note: the skills that come with Claude Code were not the same in every run.")
    out += [
        "",
        f"{'task':<11} {'on' if s['kind'] == 'run' else 'A':>5} {'off' if s['kind'] == 'run' else 'B':>5}"
        f"  {'cost':>13}  subject",
    ]
    for r in s["rows"]:
        out.append(f"{r['task']:<11} {r['a']:>5} {r['b']:>5}  {_usd(r['cost_a'])} {_usd(r['cost_b'])}  {r['subject']}")
    out += [
        "",
        f"{s['tasks']} tasks, {s['reps']} run(s) per arm, {s['model']}, Claude Code {s['version']}, {s['date']}",
    ]
    return "\n".join(out)


def card(s: dict) -> str:
    """A self-contained SVG. Contains no task names, paths, or skill names."""
    a, b = s["a"], s["b"]
    color = {"better": "#1a7f37", "worse": "#cf222e"}.get(s["verdict"] if s["kind"] == "run" else "", "#57606a")
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="330" viewBox="0 0 720 330" '
        'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif">',
        '<rect width="720" height="330" rx="12" fill="#ffffff" stroke="#d0d7de"/>',
        '<text x="36" y="46" font-size="15" fill="#57606a">skill-checkup</text>',
        f'<text x="36" y="86" font-size="28" font-weight="700" fill="{color}">{escape(headline(s))}</text>',
    ]
    for i, x in enumerate((a, b)):
        y, rate = 132 + 52 * i, x["passed"] / x["runs"]
        out += [
            f'<text x="36" y="{y + 5}" font-size="16" fill="#1f2328">{escape(x["name"])}</text>',
            f'<rect x="190" y="{y - 11}" width="300" height="22" rx="4" fill="#eaeef2"/>',
            f'<rect x="190" y="{y - 11}" width="{300 * rate:.0f}" height="22" rx="4" fill="#0969da"/>',
            f'<text x="504" y="{y + 5}" font-size="16" fill="#1f2328">{x["passed"]}/{x["runs"]} passed, '
            f"${x['cost']:.2f}/run</text>",
        ]
    out += [
        f'<text x="36" y="240" font-size="15" fill="#1f2328">Pass rate {points(s["pass"]["mean"])} points '
        f"({_range(s['pass']['ci'], points)})</text>",
        f'<text x="36" y="264" font-size="15" fill="#1f2328">Cost {percent(s["cost"]["mean"])} '
        f"({_range(s['cost']['ci'], percent)})</text>",
        f'<text x="36" y="302" font-size="13" fill="#57606a">{s["tasks"]} past fixes from one repo, {s["reps"]} '
        f"run(s) per arm, {escape(s['model'])}, {s['units']} skills or plugins, {s['date']}</text>",
        "</svg>",
    ]
    return "\n".join(out) + "\n"
