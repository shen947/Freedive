"""A local, private log of what Freedive did: ~/.freedive/history.jsonl.

It never leaves your PC. Typed text is stored only as a length, and long
numbers are masked, so the log is safe to paste into a bug report.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

from freedive.safety import private_reason, redact

MAX_LINES = 2000


def _entry(outcome) -> dict:
    said = outcome.utterance
    planned = list(getattr(outcome, "planned", []) or [])
    typed = any("text" in a.args for a in [s.action for s in outcome.steps] + planned)
    private = bool(private_reason(said)) or any(
        private_reason(v) for s in outcome.steps for v in s.action.args.values())
    steps = []
    for step in outcome.steps:
        args = {}
        for key, value in step.action.args.items():
            if key == "text" or (private and key != "app"):
                args[key] = f"<{len(value)} chars>"
            else:
                args[key] = redact(value)
        steps.append({
            "action": step.action.name,
            "args": args,
            "source": step.action.source,
            "status": step.status,
        })
    return {
        "time": _dt.datetime.now().isoformat(timespec="seconds"),
        "said": f"<{len(said)} chars, not stored>" if typed or private else redact(said)[:200],
        "route": outcome.route,
        "steps": steps,
    }


def record(path: Path, outcome) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(_entry(outcome), ensure_ascii=False) + "\n")
        _trim(path)
    except OSError:
        pass  # history is a convenience; never break a command over it


def _trim(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) > MAX_LINES:
        path.write_text("\n".join(lines[-MAX_LINES:]) + "\n", encoding="utf-8")


def read(path: Path, last: int = 20) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines()[-last:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out
