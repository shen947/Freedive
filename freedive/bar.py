"""The Freedive bar: a small strip near the bottom of the screen.

It shows that Freedive is listening, what it heard, what it did, and asks for a
typed yes before anything risky. It can also be the place you type commands.

Tkinter ships with Python on Windows, so the bar needs no extra install.
The window runs on the main thread; Freedive's work runs on another thread and
talks to it through a queue, so a slow command never freezes the bar.
"""

from __future__ import annotations

import math
import queue
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from freedive.actions import strip_control
from freedive.safety import CONFIRM_WORDS

# Brand colours (see scripts/brand/brand.py)
BG = "#11141c"
RAISED = "#1a1e28"
DEEP = "#07080d"
TEXT = "#eef0f5"
TEXT2 = "#a3a9b8"
MUTED = "#9098ab"
ACCENT = "#8fe3d2"
AMBER = "#e6b85c"
RED = "#f08a7e"
MAGIC = "#010203"  # painted transparent on Windows, for rounded corners

ICON = {"done": ("✓", ACCENT), "skipped": ("–", MUTED), "blocked": ("✗", RED), "failed": ("!", AMBER)}
WIDTH = 640


@dataclass
class State:
    kind: str                      # idle, input, listening, working, result, ask
    title: str = ""
    detail: str = ""
    lines: list[str] = field(default_factory=list)
    icon: str = ""
    color: str = ACCENT


def result_state(outcome) -> State:
    """What the bar shows after a command: the last step's message, or Freedive's reply."""
    if outcome.steps:
        last = outcome.steps[-1]
        icon, color = ICON.get(last.status, ("?", MUTED))
        if all(s.status == "done" for s in outcome.steps) and len(outcome.steps) <= 3:
            return State("result", " · ".join(strip_control(s.message) for s in outcome.steps), icon=icon, color=color)
        extra = [f"{ICON.get(s.status, ('?', MUTED))[0]} {strip_control(s.message)}" for s in outcome.steps[:-1]]
        return State("result", clip(last.message), lines=[clip(x) for x in extra[-3:]], icon=icon, color=color)
    if outcome.suggestions:
        return State("result", "Not sure what you meant.", "Did you mean: " + " | ".join(outcome.suggestions),
                     icon="?", color=AMBER)
    return State("result", strip_control(outcome.say) or "Freedive doesn't know that command yet.",
                 icon="?", color=AMBER)


# In the bar only a whole word counts: "ok" or "y" typed into another app by
# accident must not approve anything.
BAR_YES = {"yes", "haan"}
MAX_TEXT = 120  # longest line the card shows; longer AI text is cut, so it can't cover the plan
ARM_DELAY_MS = 600  # keys typed this soon after a question appears are ignored


def is_yes(answer: str) -> bool:
    return answer.strip().lower() in BAR_YES


def clip(text: str, limit: int = MAX_TEXT) -> str:
    text = " ".join(strip_control(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


assert BAR_YES <= CONFIRM_WORDS


class Bar:
    """Thread-safe front for the window. Call these from the worker thread."""

    def __init__(self, view_factory: Callable[[Bar], object] | None = None, typing: bool = False):
        self.q: queue.Queue = queue.Queue()
        self.typing = typing
        self.on_command: Callable[[str], None] | None = None
        self._view_factory = view_factory or TkView
        self.view = None

    # -- worker side ------------------------------------------------------------
    def listening(self) -> None:
        self.q.put((State("listening", "Listening", "Let go of the keys when you're done"), None))

    def working(self, heard: str) -> None:
        self.q.put((State("working", strip_control(heard)[:120], "Working"), None))

    def outcome(self, outcome) -> None:
        self.q.put((result_state(outcome), None))

    def message(self, text: str, color: str = MUTED) -> None:
        self.q.put((State("result", strip_control(text), icon="·", color=color), None))

    def ask(self, title: str, why: str = "", lines: list[str] | None = None, timeout: float | None = None) -> bool:
        """Show a card and wait for a typed answer. Anything but yes is no."""
        box: dict = {}
        done = threading.Event()
        state = State("ask", clip(title), clip(why), [clip(x) for x in (lines or [])[:8]], icon="?", color=AMBER)
        self.q.put((state, (box, done)))
        if not done.wait(timeout):
            self.q.put((State("result", "No answer, so not doing that.", icon="–", color=MUTED), None))
            return False
        return is_yes(box.get("answer", ""))

    def close(self) -> None:
        self.q.put((State("close"), None))

    # -- window side ------------------------------------------------------------
    def run(self) -> None:
        self.view = self._view_factory(self)
        self.view.start(State("input") if self.typing else State("idle"))


def _font_families():
    if sys.platform == "win32":
        return ("Segoe UI", "Cascadia Mono")
    return ("DejaVu Sans", "DejaVu Sans Mono")


class TkView:  # pragma: no cover - needs a real screen; the windows-real CI job opens it and screenshots it
    """The real window. Borderless, always on top, rounded, draggable."""

    def __init__(self, bar: Bar):
        import tkinter as tk  # noqa: PLC0415

        if sys.platform == "win32":
            try:  # crisp text on high-DPI screens
                import ctypes  # noqa: PLC0415

                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:  # noqa: BLE001, S110 - older Windows: blurry text is fine
                pass
        self.tk = tk
        self.bar = bar
        self.root = tk.Tk()
        self.root.title("Freedive")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        clear = BG
        if sys.platform == "win32":
            self.root.attributes("-transparentcolor", MAGIC)
            clear = MAGIC
        self.root.configure(bg=clear)
        self.canvas = tk.Canvas(self.root, width=WIDTH, height=72, bg=clear, highlightthickness=0, bd=0)
        self.canvas.pack()
        sans, mono = _font_families()
        self.f_main = (sans, 13)
        self.f_title = (sans, 14, "bold")
        self.f_small = (sans, 10)
        self.f_mono = (mono, 12)
        self.f_icon = (sans, 15, "bold")
        self.state = State("idle")
        self.reply = None
        self.entry = None
        self.phase = 0.0
        self.hide_after = None
        self._drag = (0, 0)
        self.canvas.bind("<ButtonPress-1>", self._drag_start)
        self.canvas.bind("<B1-Motion>", self._drag_move)
        self.placed = False

    # -- lifecycle -------------------------------------------------------------
    def start(self, first: State) -> None:
        self.show(first)
        self.root.after(30, self._poll)
        self.root.after(40, self._animate)
        self.root.mainloop()

    def _poll(self) -> None:
        try:
            while True:
                state, reply = self.bar.q.get_nowait()
                if state.kind == "close":
                    self.root.destroy()
                    return
                self.show(state, reply)
        except queue.Empty:
            pass
        self.root.after(30, self._poll)

    def _animate(self) -> None:
        if self.state.kind in ("listening", "working"):
            self.phase += 0.18
            self._draw_waves()
        self.root.after(40, self._animate)

    # -- drawing ----------------------------------------------------------------
    def _rounded(self, x1, y1, x2, y2, r, **kw):
        c = self.canvas
        for x, y in ((x1, y1), (x2 - 2 * r, y1), (x1, y2 - 2 * r), (x2 - 2 * r, y2 - 2 * r)):
            c.create_oval(x, y, x + 2 * r, y + 2 * r, outline="", **kw)
        c.create_rectangle(x1 + r, y1, x2 - r, y2, outline="", **kw)
        c.create_rectangle(x1, y1 + r, x2, y2 - r, outline="", **kw)

    def _place(self, h: int) -> None:
        self.canvas.configure(height=h)
        if not self.placed:
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            self.x, self.y_bottom = (sw - WIDTH) // 2, sh - 110
            self.placed = True
        self.root.geometry(f"{WIDTH}x{h}+{self.x}+{self.y_bottom - h}")

    def _clear(self) -> None:
        if self.entry is not None:
            self.entry.destroy()
            self.entry = None
        self.canvas.delete("all")

    def show(self, state: State, reply=None) -> None:
        if self.reply is not None:
            # Anything new while a question is open, even another question, declines it.
            self._answer("")
        self.state, self.reply = state, reply
        if self.hide_after is not None:
            self.root.after_cancel(self.hide_after)
            self.hide_after = None
        self._clear()
        kind = state.kind
        if kind == "idle":
            self.root.withdraw()
            return
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        if kind == "ask":
            self._draw_card(state)
        else:
            self._draw_pill(state)
        if kind == "result":
            self.hide_after = self.root.after(4000, self._after_result)

    def _after_result(self) -> None:
        self.hide_after = None
        self.show(State("input") if self.bar.typing else State("idle"))

    def _draw_pill(self, state: State) -> None:
        extra = len(state.lines)
        h = 64 + extra * 22
        self._place(h + 8)
        c = self.canvas
        self._rounded(4, 8, WIDTH - 4, h + 8, 18, fill=DEEP)          # soft edge
        self._rounded(2, 4, WIDTH - 2, h + 2, 18, fill=BG)
        if state.kind == "input":
            c.create_text(28, 36, text=">", fill=ACCENT, font=self.f_mono, anchor="w")
            self.entry = self.tk.Entry(self.root, bg=BG, fg=TEXT, insertbackground=ACCENT, relief="flat",
                                       font=self.f_main, highlightthickness=0, bd=0)
            hint = "Type a command, like open chrome"
            self.entry.insert(0, hint)
            self.entry.configure(fg=MUTED)

            def clear_hint(_e=None):
                if self.entry is not None and self.entry.get() == hint:
                    self.entry.delete(0, "end")
                    self.entry.configure(fg=TEXT)

            self.entry.bind("<Key>", clear_hint, add="+")
            self.entry.bind("<Button-1>", clear_hint, add="+")
            self.entry.icursor(0)
            c.create_window(50, 36, window=self.entry, anchor="w", width=WIDTH - 250, height=30)
            c.create_text(WIDTH - 24, 36, text="Enter to run · Esc to hide", fill=MUTED, font=self.f_small,
                          anchor="e")
            self.entry.bind("<Return>", self._submit_command)
            self.entry.bind("<Escape>", lambda e: self.root.iconify())
            self.entry.focus_force()
            return
        if state.kind in ("listening", "working"):
            self._draw_waves()
            c.create_text(92, 28, text=state.title, fill=TEXT, font=self.f_main, anchor="w", width=WIDTH - 120)
            c.create_text(92, 48, text=state.detail, fill=MUTED, font=self.f_small, anchor="w")
            return
        # result
        c.create_text(30, 34, text=state.icon, fill=state.color, font=self.f_icon, anchor="center")
        c.create_text(56, 34, text=state.title, fill=TEXT, font=self.f_main, anchor="w", width=WIDTH - 80)
        for i, line in enumerate(state.lines):
            c.create_text(56, 58 + i * 22, text=line, fill=TEXT2, font=self.f_small, anchor="w", width=WIDTH - 80)
        if state.detail:
            c.create_text(56, 56, text=state.detail, fill=TEXT2, font=self.f_small, anchor="w", width=WIDTH - 80)

    def _draw_waves(self) -> None:
        c = self.canvas
        c.delete("wave")
        busy = self.state.kind == "working"
        for i in range(5):
            if busy:
                amp = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(self.phase * 1.4 - i * 0.9))
            else:
                amp = 0.3 + 0.7 * abs(math.sin(self.phase * 2 + i * 1.3)) * (0.6 + 0.4 * math.sin(self.phase + i))
            bh = 6 + 26 * amp
            x = 28 + i * 9
            c.create_rectangle(x, 36 - bh / 2, x + 5, 36 + bh / 2, fill=ACCENT, outline="", tags="wave")

    def _draw_card(self, state: State) -> None:
        c = self.canvas
        # Text first, top-anchored, each block placed under the last one's real
        # bottom edge, so long text pushes the card taller instead of overlapping.
        c.create_text(30, 22, text="?", fill=AMBER, font=self.f_icon, anchor="n")
        last = c.create_text(52, 20, text=state.title, fill=TEXT, font=self.f_title, anchor="nw", width=WIDTH - 80)
        y = c.bbox(last)[3] + 8
        if state.detail:
            last = c.create_text(52, y, text=state.detail, fill=TEXT2, font=self.f_small, anchor="nw",
                                 width=WIDTH - 80)
            y = c.bbox(last)[3] + 8
        for i, line in enumerate(state.lines, 1):
            last = c.create_text(52, y, text=f"{i}. {line}", fill=TEXT, font=self.f_mono, anchor="nw",
                                 width=WIDTH - 80)
            y = c.bbox(last)[3] + 4
        y += 12
        c.create_text(70, y + 24, text="Type yes to go ahead:", fill=TEXT2, font=self.f_mono, anchor="w",
                      tags="field")
        self.entry = self.tk.Entry(self.root, bg=DEEP, fg=TEXT, insertbackground=AMBER, relief="flat",
                                   font=self.f_mono, highlightthickness=0, bd=0, state="disabled",
                                   disabledbackground=DEEP)
        c.create_window(300, y + 24, window=self.entry, anchor="w", width=WIDTH - 340, height=28)
        c.create_text(52, y + 70, text="Anything else, or Esc, cancels. Freedive never takes a spoken yes.",
                      fill=MUTED, font=self.f_small, anchor="w")
        h = y + 92
        self._place(h + 8)
        for item in (self._rounded_ids(52, y, WIDTH - 24, y + 48, 10, DEEP)
                     + self._rounded_ids(3, 3, WIDTH - 3, h + 1, 17, RAISED)
                     + self._rounded_ids(2, 2, WIDTH - 2, h + 2, 18, AMBER)
                     + self._rounded_ids(4, 8, WIDTH - 4, h + 8, 18, DEEP)):
            c.tag_lower(item)
        self.entry.bind("<Return>", lambda e: self._answer(self.entry.get()))
        self.entry.bind("<Escape>", lambda e: self._answer(""))
        # Keys already on their way to another app must not land in this box.
        self.root.after(ARM_DELAY_MS, self._arm)

    def _rounded_ids(self, x1, y1, x2, y2, r, fill) -> list[int]:
        before = set(self.canvas.find_all())
        self._rounded(x1, y1, x2, y2, r, fill=fill)
        return [i for i in self.canvas.find_all() if i not in before]

    def _arm(self) -> None:
        if self.entry is not None and self.state.kind == "ask":
            self.entry.configure(state="normal")
            self.entry.delete(0, "end")
            self.root.focus_force()
            self.entry.focus_force()

    # -- input ----------------------------------------------------------------------
    def _answer(self, text: str) -> None:
        reply, self.reply = self.reply, None
        if reply is not None:
            box, done = reply
            box["answer"] = text
            done.set()
        if self.state.kind == "ask":
            if is_yes(text):
                self.show(State("working", "Going ahead", "Working"))
            else:
                self.show(State("result", "Okay, not doing that.", icon="–", color=MUTED))

    def _submit_command(self, _event=None) -> None:
        text = self.entry.get().strip() if self.entry is not None else ""
        if not text or text == "Type a command, like open chrome":
            return
        if self.bar.on_command is not None:
            self.show(State("working", text[:120], "Working"))
            threading.Thread(target=self.bar.on_command, args=(text,), daemon=True).start()

    def _drag_start(self, e) -> None:
        self._drag = (e.x, e.y)

    def _drag_move(self, e) -> None:
        self.x = self.root.winfo_x() + e.x - self._drag[0]
        self.y_bottom = self.root.winfo_y() + e.y - self._drag[1] + self.root.winfo_height()
        self.root.geometry(f"+{self.x}+{self.root.winfo_y() + e.y - self._drag[1]}")


def available() -> bool:
    """True when a window can be opened: Tkinter is installed and there is a screen."""
    try:
        import tkinter  # noqa: PLC0415

        root = tkinter.Tk()
        root.destroy()
    except Exception:  # noqa: BLE001 - ImportError, or TclError with no display
        return False
    return True
