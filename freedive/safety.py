"""Checks every action, from a rule or from the AI, before it runs.

Two jobs:
1. Ask first before anything that sends, pays, submits, deletes, buys or
   shuts down. Skydive only pauses for messages and deletes; we cover forms,
   payments and purchases too.
2. Never touch apps on the blackout list (banking, password managers, ...).
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass

from freedive.actions import Action
from freedive.apps import is_known_alias, resolve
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

# Typed answers that count as yes to a confirmation. Anything else is no.
CONFIRM_WORDS = {"y", "yes", "haan", "ha", "han", "haa", "ok", "kar do", "karo"}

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
        # Decode %62 escapes and fold look-alike letters, as a browser would.
        lowered = normalize_for_checks(urllib.parse.unquote(name)).lower()
        squashed = re.sub(r"[\s_\-.]", "", lowered)
        for entry in self.blackout:
            # Substring on purpose: "hdfcbank.com" and "KeePassXC" must still match.
            if entry in lowered or entry.replace(" ", "") in squashed:
                return entry
        return None

    def check(self, action: Action, utterance: str = "", active_window: str | None = None,
              target_label: str | None = None) -> Verdict:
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

        reasons = []
        if action.name in {"list_controls", "click_control", "focus_control"}:
            hit = self.is_blacked_out(active_window)
            if hit:
                return Verdict(False, False, f"the active window is on your blackout list ({hit})")
        if action.name == "click_control":
            named = (_risky_words_in(target_label or "") | _risky_words_in(action.args.get("target", ""))
                     | _risky_control_words(target_label or "") | _risky_control_words(action.args.get("target", "")))
            if named:
                shown = (target_label or action.args.get("target", ""))[:60]
                reasons.append(f"the control is named '{shown}'")
            if action.source == "ai":
                reasons.append("planned by the AI")
        if action.name in {"type_text", "press_enter"}:
            hit = self.is_blacked_out(active_window)
            if hit:
                return Verdict(False, False, f"the active window is on your blackout list ({hit})")
            if active_window is None:
                reasons.append("Freedive can't tell which window has focus")
            elif _SHELL_WINDOW.search(active_window):
                reasons.append(f"the active window looks like a terminal ('{active_window[:60]}'), "
                               "where typed text can run commands")

        if action.spec.risky:
            reasons.append(action.spec.description.lower())
        words = _risky_words_in(utterance) | _risky_words_in(action.args.get("text", ""))
        if words:
            reasons.append("you said " + ", ".join(sorted(words)))
        if action.source == "ai" and action.name in {"type_text", "close_app", "open_url"}:
            reasons.append("planned by the AI")
        if action.source == "pack" and action.name in {"type_text", "open_url", "close_app"}:
            reasons.append("it comes from one of your own phrase packs")
        if action.name == "open_app":
            app = action.args.get("app", "")
            target = resolve(app)
            if target is None:
                reasons.append("it's not an app Freedive knows")
            elif action.source in {"pack", "ai"} and not is_known_alias(app):
                where = "your phrase pack" if action.source == "pack" else "the AI"
                reasons.append(f"{where} wants to open {target.kind} '{target.value}'")

        needs = bool(reasons) and self.confirm_risky
        return Verdict(True, needs, "; ".join(reasons))


_SHELLS = {
    "cmd", "powershell", "pwsh", "wscript", "cscript", "mshta", "regedit", "rundll32",
    "regsvr32", "msiexec", "bash", "wsl", "certutil", "bitsadmin", "schtasks", "reg",
}
_SHELL_WINDOW = re.compile(
    r"(command prompt|cmd\.exe|powershell|pwsh|windows terminal|terminal|bash|wsl|ubuntu|"
    r"git bash|mingw|developer prompt|anaconda prompt|administrator:|visual studio code|"
    r"\bpython\b|\bnode(?:\.js)?\b|\bipython\b|\w+@[\w.\-]+:)",
    re.I,
)
_SAFE_NAME = re.compile(r"^[\w][\w .+\-]{0,60}$", re.UNICODE)


def unsafe_app_name(name: str) -> str | None:
    """Refuse names that could run scripts, shells or network paths instead of an app."""
    stripped = name.strip()
    if stripped.startswith(("\\\\", "//")):
        return f"Freedive won't open network paths ('{name}')"
    if resolve(name) is not None:
        return None  # a known app, folder or site from the alias table
    lowered = stripped.lower().rstrip(". ")
    if not _SAFE_NAME.match(lowered) or ".." in lowered:
        return f"'{name}' doesn't look like an app name"
    if "." in lowered:
        # Not an alias and not a website: "setup.exe.", "x.wsf", "y.pif" are files.
        return f"Freedive won't run program files directly ('{name}')"
    first = lowered.split()[0]
    if any(first == s or first.startswith(s + "_") for s in _SHELLS):
        return f"Freedive won't open '{name}': it can run commands"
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
    r"\b(passwords?|passwd|pwd|passcodes?|pass words?|otps?|pins?|cvv|upi pin|atm pin|aadhaar|aadhar|"
    r"pan card|account numbers?|card numbers?|ifsc|secrets?|api keys?|tokens?|passphrases?|mpin|cvc|ssn|"
    r"login codes?|verification codes?|security codes?|one.time codes?|recovery codes?|"
    r"paasvard|paasavard|oteepee)\b",
    re.I,
)
# Hindi in Devanagari: password, OTP, PIN, Aadhaar
_SECRET_DEVANAGARI = re.compile(r"(पासवर्ड|ओटीपी|पिन|आधार|खाता संख्या)")
# 6+ digits (OTPs) or longer numbers split by spaces, dots, commas, slashes or dashes
_LONG_NUMBER = re.compile(r"(?:\d[\s.,/\-]*){6,}")


def private_reason(text: str) -> str | None:
    """Why this text should not be sent to an online AI, or None if it's fine."""
    text = normalize_for_checks(text)
    m = _SECRET_WORDS.search(text) or _SECRET_DEVANAGARI.search(text) or _SECRET_WORDS.search(normalize(text))
    if m:
        return f"it mentions '{m.group(0).lower()}'"
    if _LONG_NUMBER.search(text):
        return "it has a long number (OTPs, card, account and ID numbers stay on your PC)"
    return None


def normalize_for_checks(text: str) -> str:
    import unicodedata  # noqa: PLC0415

    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"[\u200b-\u200f\u2060-\u2064\ufeff\u00ad]", "", text)


def redact(text: str) -> str:
    """For logs: hide every digit, so no code or account number survives."""
    return re.sub(r"\d", "#", text)


_RISKY_STEMS = re.compile(
    r"\b(send|sent|pay|paid|transfer|submit|delet|remov|eras|buy|bought|purchas|order|checkout|"
    r"confirm|approv|format|uninstall)\w*",
)


# Buttons that close, discard, post, sign out, install or say yes to a prompt.
# Checked only for clicks: "close" in a spoken command is handled by close_app.
_RISKY_CONTROL = re.compile(
    r"\b(close|quit|exit|discard|don'?t save|do not save|post|publish|reply|share|forward|"
    r"sign ?out|log ?out|trash|recycle|empty|run anyway|install|allow|yes|ok|okay|continue|"
    r"accept|agree|overwrite|replace|reset|restart|shut ?down|band karo|haan)\b",
    re.I,
)


def _risky_control_words(label: str) -> set[str]:
    if not label:
        return set()
    text = normalize_for_checks(label).replace("\u2019", "'")
    return {m.group(0).lower() for m in _RISKY_CONTROL.finditer(text)}


def _risky_words_in(text: str) -> set[str]:
    if not text:
        return set()
    norm = " " + normalize(text) + " "
    found = {w for w in RISKY_WORDS if f" {w} " in norm}
    found |= {m.group(0) for m in _RISKY_STEMS.finditer(norm)}
    return found
