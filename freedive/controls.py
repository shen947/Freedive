"""Pick a control (button, menu, tab...) by what the user said. No Windows needed here.

Control names come from other apps, so they're untrusted: they're cleaned,
capped, shown to the user and matched against, never executed and never
sent to the AI.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from freedive.actions import strip_control

MAX_CONTROLS = 30
SNAPSHOT_TTL = 120  # seconds a numbered list stays valid
NAME_CAP = 60

# Control types worth listing, in Windows UI Automation terms.
ACTIONABLE = {
    "Button", "MenuItem", "TabItem", "Hyperlink", "CheckBox", "RadioButton",
    "ListItem", "TreeItem", "SplitButton", "ComboBox", "Edit", "Document",
}
FOCUSABLE = {"Edit", "ComboBox", "Document"}

# Words people add that aren't part of the control's name.
_FILLER = re.compile(r"\b(the|a|an|button|btn|menu|tab|link|box|field|option|icon|wala|vala|par|pe)\b")


@dataclass
class Control:
    name: str
    kind: str
    handle: object = None  # the platform's element, opaque here

    @property
    def label(self) -> str:
        return clean_name(self.name)


@dataclass
class Snapshot:
    window: int
    controls: list[Control] = field(default_factory=list)
    taken: float = field(default_factory=time.monotonic)

    def fresh(self, window: int, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        return self.window == window and now - self.taken < SNAPSHOT_TTL


@dataclass
class Pick:
    control: Control | None = None
    error: str = ""


def clean_name(name: str) -> str:
    name = " ".join(strip_control(name or "").split())
    return name[:NAME_CAP] + ("…" if len(name) > NAME_CAP else "")


def keep(controls: list[Control]) -> list[Control]:
    """Named, actionable, de-duplicated, capped."""
    out: list[Control] = []
    seen: set[tuple[str, str]] = set()
    for c in controls:
        label = c.label
        if not label or c.kind not in ACTIONABLE:
            continue
        key = (label.lower(), c.kind)
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
        if len(out) == MAX_CONTROLS:
            break
    return out


def format_list(controls: list[Control]) -> str:
    if not controls:
        return "This window doesn't show any named controls (some apps hide them)."
    lines = [f"{i:>2}. {c.label}  ({c.kind.lower()})" for i, c in enumerate(controls, 1)]
    return "Say 'click' and a number or name:\n" + "\n".join(lines)


def _simplify(text: str) -> str:
    text = _FILLER.sub(" ", text.lower())
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def pick(controls: list[Control], target: str, by_number: bool = True, kinds: set[str] | None = None) -> Pick:
    """Choose one control. Refuse when the match is ambiguous rather than guess."""
    pool = [c for c in controls if kinds is None or c.kind in kinds]
    t = target.strip().lower()
    if by_number and t.isdigit():
        i = int(t)
        if 1 <= i <= len(controls):
            return Pick(controls[i - 1])
        return Pick(error=f"There's no control number {i}. Say 'show controls' to see the list.")
    want = _simplify(t)
    if not want:
        return Pick(error="Which control? Say 'show controls' to see them.")
    names = [(c, _simplify(c.name)) for c in pool]

    exact = [c for c, n in names if n == want]
    if exact:
        return Pick(exact[0])

    whole = [c for c, n in names if re.search(rf"\b{re.escape(want)}\b", n)]
    if len(whole) == 1:
        return Pick(whole[0])
    if len(whole) > 1:
        shown = ", ".join(f"'{c.label}'" for c in whole[:3])
        return Pick(error=f"More than one control matches: {shown}. Say the full name or a number.")

    scored = sorted(((fuzz.WRatio(want, n), c) for c, n in names if n), key=lambda x: -x[0])
    if scored and scored[0][0] >= 72 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 10):
        return Pick(scored[0][1])
    return Pick(error=f"Couldn't find '{clean_name(target)}' here. Say 'show controls' to see what's clickable.")
