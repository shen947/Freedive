"""The bar's logic, without a window: what it shows and how it answers."""

import threading

from freedive.actions import Action
from freedive.bar import Bar, State, is_yes, result_state
from freedive.core import Outcome, Step


def _outcome(*steps):
    o = Outcome("x", "rule")
    o.steps = [Step(Action("volume_up"), status, msg) for status, msg in steps]
    return o


def test_result_joins_short_successful_runs():
    s = result_state(_outcome(("done", "Opening Notepad"), ("done", "Typed 13 characters")))
    assert s.title == "Opening Notepad · Typed 13 characters" and s.icon == "✓"


def test_result_shows_the_failed_step_first():
    s = result_state(_outcome(("done", "Opening Notepad"), ("blocked", "Blocked: on your blackout list")))
    assert s.title.startswith("Blocked") and s.icon == "✗" and s.lines == ["✓ Opening Notepad"]


def test_result_without_steps_shows_reply_or_suggestions():
    o = Outcome("x", "none", say="Freedive doesn't know that command yet.")
    assert result_state(o).title == "Freedive doesn't know that command yet."
    o.suggestions = ["open chrome"]
    assert "open chrome" in result_state(o).detail


def test_control_characters_never_reach_the_window():
    s = result_state(_outcome(("done", "Opening \x1b[2Jevil\u202e")))
    assert "\x1b" not in s.title and "\u202e" not in s.title


def test_only_typed_yes_counts():
    assert is_yes(" Yes ") and is_yes("haan") and not is_yes("yes please") and not is_yes("")


class FakeView:
    """Answers every question with a fixed reply, like a person typing it."""

    answer = "yes"

    def __init__(self, bar):
        self.bar = bar
        self.shown = []

    def start(self, first):
        self.shown.append(first.kind)
        while True:
            state, reply = self.bar.q.get()
            self.shown.append(state.kind)
            if state.kind == "close":
                return
            if reply is not None:
                box, done = reply
                box["answer"] = self.answer
                done.set()


def _run(answer):
    FakeView.answer = answer
    views = []
    bar = Bar(view_factory=lambda b: views.append(FakeView(b)) or views[-1])
    got = {}
    t = threading.Thread(target=bar.run)
    t.start()
    got["v"] = bar.ask("Shut down the PC in 30 seconds", lines=["shutdown()"])
    bar.close()
    t.join(5)
    return got["v"], views[0].shown


def test_ask_waits_for_typed_yes():
    ok, shown = _run("yes")
    assert ok is True and shown == ["idle", "ask", "close"]


def test_ask_anything_else_is_no():
    ok, _ = _run("sure, whatever")
    assert ok is False


def test_ask_times_out_as_no():
    bar = Bar(view_factory=lambda b: None)
    assert bar.ask("Delete it?", timeout=0.05) is False


def test_states_are_queued_in_order():
    bar = Bar(view_factory=lambda b: None)
    bar.listening()
    bar.working("open chrome")
    bar.message("hi")
    kinds = [bar.q.get()[0].kind for _ in range(3)]
    assert kinds == ["listening", "working", "result"]
    assert isinstance(State("idle"), State)
