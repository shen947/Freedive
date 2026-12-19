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
        lowered = normalize_for_checks(name).lower()
        looks_like_web = "." in lowered or "/" in lowered
        for entry in self.blackout:
            if re.search(rf"(?<!\w){re.escape(entry)}(?!\w)", lowered):
                return entry
            # Domains glue words together: "hdfcbank.com" must still match "bank".
            if looks_like_web and entry.replace(" ", "") in lowered.replace(" ", ""):
                return entry
        return None

    def check(self, action: Action, utterance: str = "", active_window: str | None = None) -> Verdict:
        target = action.args.get("app") or action.args.get("url")
        hit = self.is_blacked_out(target)
        if hit:
            return Verdict(False, False, f"'{target}' is on your blackout list ({hit})")

        if action.name == "open_url":
            problem = unsafe_url(action.args.get("url", ""))
            if problem:
                return Verdict(False, False, problem)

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
        if action.source == "pack" and action.name in {"type_text", "open_url", "close_app"}:
            reasons.append("it comes from one of your own phrase packs")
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


_URL_SCHEME = re.compile(r"^([a-z][a-z0-9+.\-]*):", re.I)


def unsafe_url(url: str) -> str | None:
    """Only web pages and email links. No file:, javascript:, ms-settings: or app links."""
    url = url.strip()
    m = _URL_SCHEME.match(url)
    if m is None:
        return None  # "github.com" -> opened as https://github.com
    scheme = m.group(1).lower()
    if scheme in ("http", "https", "mailto"):
        if scheme == "mailto" or "//" in url:
            return None
    return f"Freedive only opens web and email links, not '{scheme}:'"


_SECRET_WORDS = re.compile(
    r"\b(password|passcode|pass word|otp|pin|cvv|upi pin|atm pin|aadhaar|aadhar|pan card|"
    r"account number|card number|ifsc|secret|api key|token)\b",
    re.I,
)
_LONG_NUMBER = re.compile(r"(?:\d[\s-]?){9,}")


def private_reason(text: str) -> str | None:
    """Why this text should not be sent to an online AI, or None if it's fine."""
    text = normalize_for_checks(text)
    m = _SECRET_WORDS.search(text)
    if m:
        return f"it mentions '{m.group(0).lower()}'"
    if _LONG_NUMBER.search(text):
        return "it has a long number (card, account or ID numbers stay on your PC)"
    return None


def normalize_for_checks(text: str) -> str:
    import unicodedata  # noqa: PLC0415

    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"[\u200b-\u200f\u2060-\u2064\ufeff\u00ad]", "", text)


def redact(text: str) -> str:
    """For logs: hide digits that could be codes or account numbers."""
    return re.sub(r"\d{3,}", lambda m: "#" * len(m.group(0)), text)


def _risky_words_in(text: str) -> set[str]:
    if not text:
        return set()
    norm = " " + normalize(text) + " "
    return {w for w in RISKY_WORDS if f" {w} " in norm}
