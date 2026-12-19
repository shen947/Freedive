"""Checks every action, from a rule or from the AI, before it runs.

Two jobs:
1. Ask first before anything that sends, pays, submits, deletes, buys or
   shuts down. Skydive only pauses for messages and deletes; we cover forms,
   payments and purchases too.
2. Never touch apps on the blackout list (banking, password managers, ...).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from freedive.actions import Action
from freedive.apps import resolve
from freedive.normalize import normalize

# Words in what the user said, or in text we'd type, that mean "this matters".
RISKY_WORDS = {
    # English
    "send", "pay", "payment", "transfer", "submit", "delete", "remove", "erase",
    "buy", "purchase", "order", "checkout", "confirm", "approve", "format", "uninstall",
    # Hinglish
    "bhejo", "bhej", "paise", "paisa", "payment karo", "delete karo", "hatao", "mita",
    "mitao", "khareedo", "kharido", "order karo", "submit karo",
}

DEFAULT_BLACKOUT = [
    "bank", "netbanking", "net banking", "paytm", "phonepe", "gpay", "google pay",
    "1password", "bitwarden", "keepass", "lastpass", "dashlane", "password",
]


@dataclass
class Verdict:
    allowed: bool
    needs_confirm: bool
    reason: str = ""


class SafetyGate:
    def __init__(self, blackout: list[str] | None = None, confirm_risky: bool = True):
        self.blackout = [b.lower() for b in (blackout if blackout is not None else DEFAULT_BLACKOUT)]
        self.confirm_risky = confirm_risky

    def is_blacked_out(self, name: str | None) -> str | None:
        if not name:
            return None
        lowered = name.lower()
        for entry in self.blackout:
            if re.search(rf"(?<!\w){re.escape(entry)}(?!\w)", lowered):
                return entry
        return None

    def check(self, action: Action, utterance: str = "", active_window: str | None = None) -> Verdict:
        target = action.args.get("app") or action.args.get("url")
        hit = self.is_blacked_out(target)
        if hit:
            return Verdict(False, False, f"'{target}' is on your blackout list ({hit})")

        if action.name == "open_app":
            problem = unsafe_app_name(action.args.get("app", ""))
            if problem:
                return Verdict(False, False, problem)

        if action.name in {"type_text", "press_enter"}:
            hit = self.is_blacked_out(active_window)
            if hit:
                return Verdict(False, False, f"the active window is on your blackout list ({hit})")

        reasons = []
        if action.spec.risky:
            reasons.append(action.spec.description.lower())
        words = _risky_words_in(utterance) | _risky_words_in(action.args.get("text", ""))
        if words:
            reasons.append("you said " + ", ".join(sorted(words)))
        if action.source == "ai" and action.name in {"type_text", "close_app", "open_url"}:
            reasons.append("planned by the AI")
        if action.name == "open_app" and resolve(action.args.get("app", "")) is None:
            reasons.append("it's not an app Freedive knows")

        needs = bool(reasons) and self.confirm_risky
        return Verdict(True, needs, "; ".join(reasons))


_SHELLS = {
    "cmd", "powershell", "pwsh", "wscript", "cscript", "mshta", "regedit", "rundll32",
    "regsvr32", "msiexec", "bash", "wsl", "certutil", "bitsadmin", "schtasks", "reg",
}
_SAFE_NAME = re.compile(r"^[\w][\w .+\-]{0,60}$", re.UNICODE)


def unsafe_app_name(name: str) -> str | None:
    """Refuse names that could run scripts or shells instead of opening an app."""
    if resolve(name) is not None:
        return None  # a known app, folder or site from the alias table
    lowered = name.lower().strip()
    if not _SAFE_NAME.match(lowered) or ".." in lowered:
        return f"'{name}' doesn't look like an app name"
    first = lowered.split()[0] if lowered else ""
    if first in _SHELLS or first.removesuffix(".exe") in _SHELLS:
        return f"Freedive won't open '{name}': it can run commands"
    if re.search(r"\.(exe|bat|cmd|ps1|vbs|js|msi|lnk|scr|hta|com)$", lowered):
        return f"Freedive won't run program files directly ('{name}')"
    return None


def _risky_words_in(text: str) -> set[str]:
    if not text:
        return set()
    norm = " " + normalize(text) + " "
    return {w for w in RISKY_WORDS if f" {w} " in norm}
