"""The fixed list of things Freedive can do.

Rules and the AI fallback can only ask for actions in this catalog. Anything
else is rejected, so a confused model can't invent a dangerous command.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ActionSpec:
    name: str
    description: str
    args: tuple[str, ...] = ()
    risky: bool = False  # always asks before running


CATALOG: dict[str, ActionSpec] = {
    spec.name: spec
    for spec in [
        ActionSpec("open_app", "Open an app, folder or website by name", ("app",)),
        ActionSpec("close_app", "Close an app by name (unsaved work may be lost)", ("app",), risky=True),
        ActionSpec("volume_up", "Turn the volume up"),
        ActionSpec("volume_down", "Turn the volume down"),
        ActionSpec("mute", "Mute or unmute"),
        ActionSpec("brightness_up", "Make the screen brighter"),
        ActionSpec("brightness_down", "Make the screen dimmer"),
        ActionSpec("media_play_pause", "Play or pause music or video"),
        ActionSpec("media_next", "Next track"),
        ActionSpec("media_previous", "Previous track"),
        ActionSpec("lock_screen", "Lock the PC"),
        ActionSpec("screenshot", "Save a screenshot to Pictures/Freedive"),
        ActionSpec("show_desktop", "Minimize everything and show the desktop"),
        ActionSpec("minimize_window", "Minimize the current window"),
        ActionSpec("maximize_window", "Maximize the current window"),
        ActionSpec("switch_window", "Switch to the next window"),
        ActionSpec("search_web", "Search Google", ("query",)),
        ActionSpec("play_youtube", "Search YouTube and open the results", ("query",)),
        ActionSpec("open_url", "Open a web address", ("url",)),
        ActionSpec("type_text", "Type text into the active window", ("text",)),
        ActionSpec("list_controls", "List the buttons, menus and fields in the active window"),
        ActionSpec("click_control", "Click a button, menu, tab or link in the active window by name or number",
                   ("target",)),
        ActionSpec("focus_control", "Put the cursor in a text box in the active window by name", ("target",)),
        ActionSpec("press_enter", "Press Enter, which often sends or submits", (), risky=True),
        ActionSpec("tell_time", "Say the current time"),
        ActionSpec("tell_date", "Say today's date"),
        ActionSpec("shutdown", "Shut down the PC in 30 seconds", (), risky=True),
        ActionSpec("restart", "Restart the PC in 30 seconds", (), risky=True),
    ]
}


@dataclass
class Action:
    name: str
    args: dict[str, str] = field(default_factory=dict)
    source: str = "rule"  # "rule" (built-in pack), "pack" (your own pack) or "ai"

    @property
    def spec(self) -> ActionSpec:
        return CATALOG[self.name]

    def human(self) -> str:
        """Plain-language description for confirmations: 'Close an app...: spotify'."""
        base = self.spec.description if self.name in CATALOG else self.name
        if not self.args:
            return base
        return f"{base}: " + ", ".join(f'"{strip_control(v)}"' for v in self.args.values())

    def describe(self) -> str:
        if not self.args:
            return self.name
        inner = ", ".join(f'{k}="{strip_control(v)}"' for k, v in self.args.items())
        return f"{self.name}({inner})"


def validate(action: Action) -> str | None:
    """Return an error message, or None if the action is allowed."""
    spec = CATALOG.get(action.name)
    if spec is None:
        return f"unknown action '{action.name}'"
    missing = [a for a in spec.args if not str(action.args.get(a, "")).strip()]
    if missing:
        return f"'{action.name}' needs {', '.join(missing)}"
    extra = [a for a in action.args if a not in spec.args]
    if extra:
        return f"'{action.name}' does not take {', '.join(extra)}"
    for key, value in action.args.items():
        if not isinstance(value, str) or len(value) > 500:
            return f"argument '{key}' must be text under 500 characters"
        if CONTROL_CHARS.search(value):
            # A newline in typed text would press Enter and skip the "send?" check;
            # escape codes could rewrite what the terminal shows.
            return f"argument '{key}' contains control characters (like a hidden Enter)"
    return None


# Control characters, zero-width characters and text-direction overrides.
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]")


def strip_control(text: str) -> str:
    """Remove characters that can press keys or fake what the terminal shows."""
    return CONTROL_CHARS.sub(" ", text)
