"""WindowsExecutor logic, tested off Windows with a fake Windows layer.

Real behaviour on Windows is covered by the windows-real CI job; these tests
pin down exactly what Freedive asks Windows to do.
"""

import subprocess

import pytest

from freedive import controls as ctl
from freedive import executor as ex
from freedive.actions import Action


class FakeUser32:
    def __init__(self):
        self.calls = []
        self.foreground = 100
        self.esc_down = False

    def keybd_event(self, vk, scan, flags, extra):
        self.calls.append(("key", vk, flags))

    def GetForegroundWindow(self):  # noqa: N802 - mirrors the Win32 name
        return self.foreground

    def GetAsyncKeyState(self, vk):  # noqa: N802
        return 0x8000 if (vk == 0x1B and self.esc_down) else 0

    def ShowWindow(self, hwnd, cmd):  # noqa: N802
        self.calls.append(("show", hwnd, cmd))

    def LockWorkStation(self):  # noqa: N802
        self.calls.append(("lock",))


class FakeGui:
    def __init__(self):
        self.calls = []
        self.FAILSAFE = False

    def write(self, text, interval=0):
        self.calls.append(("write", text))

    def hotkey(self, *keys):
        self.calls.append(("hotkey", keys))

    def press(self, key):
        self.calls.append(("press", key))

    def screenshot(self, path):
        self.calls.append(("screenshot", path))


@pytest.fixture
def win(monkeypatch, tmp_path):
    w = object.__new__(ex.WindowsExecutor)
    w.user32 = FakeUser32()
    w.started, w.browsed, w.ran = [], [], []
    monkeypatch.setattr(ex.os, "startfile", lambda t: w.started.append(t), raising=False)
    monkeypatch.setattr(ex.webbrowser, "open", lambda u: w.browsed.append(u))

    def fake_run(args, **kw):
        w.ran.append((args, kw))
        return subprocess.CompletedProcess(args, w.returncode, stdout=w.stdout, stderr="")

    w.returncode, w.stdout = 0, ""
    monkeypatch.setattr(ex.subprocess, "run", fake_run)
    gui = FakeGui()
    monkeypatch.setattr(ex, "_need_pyautogui", lambda: gui)
    w.gui = gui
    monkeypatch.setattr(w, "_wait_for_new_window", lambda before, timeout=4.0: None)
    monkeypatch.setattr(ex.Path, "home", lambda: tmp_path)
    return w


def test_open_known_app_uses_shellexecute_not_a_shell(win):
    assert win.run(Action("open_app", {"app": "chrome"})) == "Opening Chrome"
    assert win.started == ["chrome"]
    assert not win.ran  # no subprocess, no cmd.exe


def test_open_website_alias_goes_to_browser(win):
    win.run(Action("open_app", {"app": "github"}))
    assert win.browsed == ["https://github.com"] and not win.started


def test_open_unknown_app_lets_windows_try(win):
    assert win.run(Action("open_app", {"app": "obs studio"})) == "Trying to open obs studio"
    assert win.started == ["obs studio"]


def test_missing_app_gives_a_clear_error(win, monkeypatch):
    def boom(t):
        raise OSError("not found")
    monkeypatch.setattr(ex.os, "startfile", boom, raising=False)
    with pytest.raises(ex.ActionError, match="Is it installed"):
        win.run(Action("open_app", {"app": "chrome"}))


def test_close_app_uses_taskkill_with_argument_list(win):
    assert win.run(Action("close_app", {"app": "spotify"})) == "Closing Spotify"
    args, _ = win.ran[0]
    assert args == ["taskkill", "/IM", "Spotify.exe"]


def test_close_unknown_app_refuses(win):
    with pytest.raises(ex.ActionError, match="nothing was closed"):
        win.run(Action("close_app", {"app": "something odd"}))
    assert not win.ran


def test_close_app_not_running(win):
    win.returncode = 128
    with pytest.raises(ex.ActionError, match="doesn't seem to be running"):
        win.run(Action("close_app", {"app": "spotify"}))


@pytest.mark.parametrize("action, vk, presses", [
    ("volume_up", 0xAF, 5), ("volume_down", 0xAE, 5), ("mute", 0xAD, 1),
    ("media_play_pause", 0xB3, 1), ("media_next", 0xB0, 1), ("media_previous", 0xB1, 1),
])
def test_media_keys(win, action, vk, presses):
    win.run(Action(action))
    downs = [c for c in win.user32.calls if c == ("key", vk, 0)]
    ups = [c for c in win.user32.calls if c == ("key", vk, 2)]
    assert len(downs) == len(ups) == presses


def test_brightness_reports_level(win):
    win.stdout = "True\n70"
    assert win.run(Action("brightness_up")) == "Brightness 70%"
    script = win.ran[0][0][-1]
    assert "+(20)" in script


def test_brightness_unsupported_screen(win):
    win.returncode = 1
    with pytest.raises(ex.ActionError, match="doesn't let apps change brightness"):
        win.run(Action("brightness_down"))


def test_window_and_screen_actions(win):
    win.run(Action("minimize_window"))
    win.run(Action("maximize_window"))
    win.run(Action("lock_screen"))
    assert ("show", 100, 6) in win.user32.calls and ("show", 100, 3) in win.user32.calls
    assert ("lock",) in win.user32.calls
    win.run(Action("show_desktop"))
    win.run(Action("switch_window"))
    assert ("hotkey", ("win", "d")) in win.gui.calls and ("hotkey", ("alt", "tab")) in win.gui.calls


def test_screenshot_saved_in_pictures(win, tmp_path):
    msg = win.run(Action("screenshot"))
    assert str(tmp_path / "Pictures" / "Freedive") in msg
    assert win.gui.calls[0][0] == "screenshot"


def test_typing_ascii_writes_directly(win):
    assert win.run(Action("type_text", {"text": "See you at 10"})) == "Typed 13 characters"
    assert win.gui.calls == [("write", "See you at 10")]


def test_typing_hindi_goes_through_utf8_clipboard(win):
    win.run(Action("type_text", {"text": "कल मिलते हैं"}))
    args, kw = win.ran[0]
    assert args[0] == "powershell" and kw["encoding"] == "utf-8" and kw["input"] == "कल मिलते हैं"
    assert ("hotkey", ("ctrl", "v")) in win.gui.calls


def test_power_actions_give_30_seconds(win):
    assert "30 seconds" in win.run(Action("shutdown"))
    assert win.ran[0][0] == ["shutdown", "/s", "/t", "30"]
    win.run(Action("restart"))
    assert win.ran[1][0] == ["shutdown", "/r", "/t", "30"]


def test_esc_stops(win):
    assert not win.stop_requested()
    win.user32.esc_down = True
    assert win.stop_requested()


def test_unknown_action_is_reported():
    with pytest.raises(ex.ActionError, match="not supported"):
        ex.Executor().run(Action("teleport"))


# --- click by name, with fake UI Automation controls -------------------------------

class FakeEl:
    def __init__(self, works=("invoke",)):
        self.works, self.done = works, []

    def __getattr__(self, name):
        if name in ("invoke", "toggle", "select", "expand", "click_input", "set_focus"):
            def call():
                if name not in self.works:
                    raise RuntimeError("pattern not supported")
                self.done.append(name)
            return call
        raise AttributeError(name)


def _controls(win, monkeypatch, items):
    found = [ctl.Control(n, t, FakeEl(w)) for n, t, w in items]
    monkeypatch.setattr(win, "_read_controls", lambda: (win.user32.foreground, ctl.keep(found)))
    return found


def test_click_by_name(win, monkeypatch):
    found = _controls(win, monkeypatch, [("Save", "Button", ("invoke",)), ("Cancel", "Button", ("invoke",))])
    assert win.run(Action("click_control", {"target": "save"})) == "Clicked 'Save'"
    assert found[0].handle.done == ["invoke"]


def test_click_falls_back_through_patterns(win, monkeypatch):
    found = _controls(win, monkeypatch, [("Dark mode", "CheckBox", ("toggle",))])
    win.run(Action("click_control", {"target": "dark mode"}))
    assert found[0].handle.done == ["toggle"]


def test_click_that_nothing_accepts(win, monkeypatch):
    _controls(win, monkeypatch, [("Weird", "Button", ())])
    with pytest.raises(ex.ActionError, match="didn't respond"):
        win.run(Action("click_control", {"target": "weird"}))


def test_numbers_need_a_fresh_list(win, monkeypatch):
    _controls(win, monkeypatch, [("Save", "Button", ("invoke",))])
    with pytest.raises(ex.ActionError, match="show controls"):
        win.run(Action("click_control", {"target": "1"}))
    listing = win.run(Action("list_controls"))
    assert "Save" in listing
    assert win.run(Action("click_control", {"target": "1"})) == "Clicked 'Save'"
    win.user32.foreground = 200  # another window took focus: old numbers are void
    with pytest.raises(ex.ActionError, match="show controls"):
        win.run(Action("click_control", {"target": "1"}))


def test_resolve_target_shows_real_name_to_the_gate(win, monkeypatch):
    _controls(win, monkeypatch, [("Place order", "Button", ("invoke",))])
    win.run(Action("list_controls"))
    assert win.resolve_target(Action("click_control", {"target": "1"})) == "Place order"
    assert win.resolve_target(Action("volume_up")) is None


def test_uia_missing_gives_install_hint(win, monkeypatch):
    import builtins
    real_import = builtins.__import__

    def no_pywinauto(name, *a, **k):
        if name == "pywinauto":
            raise ImportError
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_pywinauto)
    with pytest.raises(ex.ActionError, match="Windows extras"):
        win._uia_window()


def test_default_executor_off_windows_is_dry_run(monkeypatch):
    monkeypatch.setattr(ex, "IS_WINDOWS", False)
    assert isinstance(ex.default_executor(), ex.DryRunExecutor)
    with pytest.raises(RuntimeError):
        ex.WindowsExecutor()
