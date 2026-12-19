"""Carry out actions on the computer.

WindowsExecutor does the real work. DryRunExecutor only says what it would do,
which is the default on other systems and with --dry-run.
"""

from __future__ import annotations

import datetime as _dt
import os
import platform
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path

from freedive.actions import Action
from freedive.apps import resolve

IS_WINDOWS = platform.system() == "Windows"


class ActionError(Exception):
    """An action could not be carried out. The message is shown to the user."""


class Executor:
    def run(self, action: Action) -> str:
        handler = getattr(self, f"do_{action.name}", None)
        if handler is None:
            raise ActionError(f"'{action.name}' is not supported on this computer yet")
        return handler(**action.args)

    def active_window_title(self) -> str | None:
        return None

    def stop_requested(self) -> bool:
        """True if the user is holding Esc: stops a multi-step plan between steps."""
        return False

    # Actions that work the same everywhere -----------------------------------

    def do_tell_time(self) -> str:
        return "It's " + _dt.datetime.now().strftime("%I:%M %p").lstrip("0")

    def do_tell_date(self) -> str:
        return "Today is " + _dt.datetime.now().strftime("%A, %d %B %Y")

    def do_search_web(self, query: str) -> str:
        self._browse("https://www.google.com/search?q=" + urllib.parse.quote_plus(query))
        return f"Searching Google for {query}"

    def do_play_youtube(self, query: str) -> str:
        self._browse("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query))
        return f"Opening YouTube results for {query}"

    def do_open_url(self, url: str) -> str:
        if not url.lower().startswith(("http://", "https://", "mailto:")):
            url = "https://" + url
        self._browse(url)
        return f"Opening {url}"

    def _browse(self, url: str) -> None:
        webbrowser.open(url)


class DryRunExecutor(Executor):
    """Prints what would happen. Touches nothing."""

    def active_window_title(self) -> str | None:
        return "(dry run)"

    def run(self, action: Action) -> str:
        if action.name in {"tell_time", "tell_date"}:
            return super().run(action)
        detail = ""
        if action.name == "open_app":
            target = resolve(action.args["app"])
            detail = f" -> {target.kind}: {target.value}" if target else " -> unknown app"
        return f"[dry run] would {action.describe()}{detail}"


class WindowsExecutor(Executor):
    VK_VOLUME_MUTE = 0xAD
    VK_VOLUME_DOWN = 0xAE
    VK_VOLUME_UP = 0xAF
    VK_MEDIA_NEXT = 0xB0
    VK_MEDIA_PREV = 0xB1
    VK_MEDIA_PLAY_PAUSE = 0xB3

    def __init__(self) -> None:
        if not IS_WINDOWS:
            raise RuntimeError("WindowsExecutor only runs on Windows")
        import ctypes  # noqa: PLC0415

        self.user32 = ctypes.windll.user32

    # helpers --------------------------------------------------------------

    def _key(self, vk: int, times: int = 1) -> None:
        for _ in range(times):
            self.user32.keybd_event(vk, 0, 0, 0)
            self.user32.keybd_event(vk, 0, 2, 0)  # KEYEVENTF_KEYUP

    def _hotkey(self, *keys: str) -> None:
        pyautogui = _need_pyautogui()
        pyautogui.hotkey(*keys)

    def _start(self, target: str) -> None:
        # ShellExecute resolves App Paths (chrome, code, winword) and URI schemes
        # (ms-settings:, spotify:). No shell is involved, so nothing in the name
        # can be run as a second command.
        try:
            os.startfile(target)  # type: ignore[attr-defined]  # noqa: S606
        except OSError as exc:
            raise ActionError(f"Windows couldn't find '{target}'. Is it installed?") from exc

    def _powershell(self, script: str) -> str:
        done = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                              capture_output=True, text=True, timeout=15)
        if done.returncode != 0:
            raise ActionError(done.stderr.strip() or "PowerShell command failed")
        return done.stdout.strip()

    def stop_requested(self) -> bool:
        VK_ESCAPE = 0x1B  # noqa: N806
        return bool(self.user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)

    def active_window_title(self) -> str | None:
        import ctypes  # noqa: PLC0415

        hwnd = self.user32.GetForegroundWindow()
        length = self.user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        self.user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value or None

    # apps -------------------------------------------------------------------

    def _wait_for_new_window(self, before: int, timeout: float = 4.0) -> None:
        """After launching, wait until a different window has focus, so the next
        step (typing) goes to the new app, not to Freedive's own console."""
        import time  # noqa: PLC0415

        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.user32.GetForegroundWindow() != before:
                time.sleep(0.3)  # let the window finish drawing
                return
            time.sleep(0.1)

    def do_open_app(self, app: str) -> str:
        before = self.user32.GetForegroundWindow()
        message = self._open_app(app)
        self._wait_for_new_window(before)
        return message

    def _open_app(self, app: str) -> str:
        target = resolve(app)
        if target is None:
            # Let Windows try: works for anything registered in App Paths.
            # The safety gate has already refused paths, scripts and shells.
            self._start(app)
            return f"Trying to open {app}"
        if target.kind == "url":
            self._browse(target.value)
        else:
            self._start(target.value)
        return f"Opening {target.label or app}"

    def do_close_app(self, app: str) -> str:
        target = resolve(app)
        image = target.process if target and target.process else None
        if not image:
            raise ActionError(f"I don't know which program {app} is, so I won't close anything")
        done = subprocess.run(["taskkill", "/IM", image], capture_output=True, text=True)
        if done.returncode != 0:
            raise ActionError(f"{target.label} doesn't seem to be running")
        return f"Closing {target.label}"

    # sound, media, screen -----------------------------------------------------

    def do_volume_up(self) -> str:
        self._key(self.VK_VOLUME_UP, 5)
        return "Volume up"

    def do_volume_down(self) -> str:
        self._key(self.VK_VOLUME_DOWN, 5)
        return "Volume down"

    def do_mute(self) -> str:
        self._key(self.VK_VOLUME_MUTE)
        return "Toggled mute"

    def do_media_play_pause(self) -> str:
        self._key(self.VK_MEDIA_PLAY_PAUSE)
        return "Play/pause"

    def do_media_next(self) -> str:
        self._key(self.VK_MEDIA_NEXT)
        return "Next track"

    def do_media_previous(self) -> str:
        self._key(self.VK_MEDIA_PREV)
        return "Previous track"

    def _brightness(self, step: int) -> str:
        script = (
            "$b=(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness).CurrentBrightness;"
            f"$n=[Math]::Max(0,[Math]::Min(100,$b+({step})));"
            "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,$n);$n"
        )
        try:
            level = self._powershell(script).splitlines()[-1]
        except (ActionError, IndexError) as exc:
            raise ActionError("This screen doesn't let apps change brightness (common on desktops)") from exc
        return f"Brightness {level}%"

    def do_brightness_up(self) -> str:
        return self._brightness(20)

    def do_brightness_down(self) -> str:
        return self._brightness(-20)

    def do_lock_screen(self) -> str:
        self.user32.LockWorkStation()
        return "Locked"

    def do_screenshot(self) -> str:
        pyautogui = _need_pyautogui()
        folder = Path.home() / "Pictures" / "Freedive"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"screenshot-{_dt.datetime.now():%Y%m%d-%H%M%S}.png"
        pyautogui.screenshot(str(path))
        return f"Saved {path}"

    # windows ---------------------------------------------------------------

    def do_show_desktop(self) -> str:
        self._hotkey("win", "d")
        return "Showing the desktop"

    def do_minimize_window(self) -> str:
        self.user32.ShowWindow(self.user32.GetForegroundWindow(), 6)  # SW_MINIMIZE
        return "Minimized"

    def do_maximize_window(self) -> str:
        self.user32.ShowWindow(self.user32.GetForegroundWindow(), 3)  # SW_MAXIMIZE
        return "Maximized"

    def do_switch_window(self) -> str:
        self._hotkey("alt", "tab")
        return "Switched window"

    # typing -----------------------------------------------------------------

    def do_type_text(self, text: str) -> str:
        pyautogui = _need_pyautogui()
        if text.isascii():
            pyautogui.write(text, interval=0.01)
        else:
            # pyautogui can't type non-ASCII; paste it instead.
            script = ("[Console]::InputEncoding=[Text.Encoding]::UTF8;"
                      "Set-Clipboard -Value ([Console]::In.ReadToEnd())")
            subprocess.run(["powershell", "-NoProfile", "-Command", script],
                           input=text, encoding="utf-8", check=False)
            pyautogui.hotkey("ctrl", "v")
        return f"Typed {len(text)} characters"

    def do_press_enter(self) -> str:
        _need_pyautogui().press("enter")
        return "Pressed Enter"

    # power ------------------------------------------------------------------

    def do_shutdown(self) -> str:
        subprocess.run(["shutdown", "/s", "/t", "30"], check=False)
        return "Shutting down in 30 seconds. Run 'shutdown /a' to stop it"

    def do_restart(self) -> str:
        subprocess.run(["shutdown", "/r", "/t", "30"], check=False)
        return "Restarting in 30 seconds. Run 'shutdown /a' to stop it"


def _need_pyautogui():
    try:
        import pyautogui  # noqa: PLC0415
    except ImportError as exc:
        raise ActionError("This needs the Windows extras: pip install \"freedive[windows]\"") from exc
    pyautogui.FAILSAFE = True
    return pyautogui


def default_executor(dry_run: bool = False) -> Executor:
    if dry_run or not IS_WINDOWS:
        return DryRunExecutor()
    return WindowsExecutor()
