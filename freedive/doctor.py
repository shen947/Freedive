"""`freedive doctor`: check the setup and say exactly what to fix."""

from __future__ import annotations

import importlib.util
import platform
import sys
from collections.abc import Callable

from freedive import __version__
from freedive.config import HOME, PROVIDERS, Config
from freedive.rules import RuleBook


def _has(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def run_doctor(out: Callable[[str], None] = print, ping: bool = False) -> int:
    problems = 0

    def ok(msg: str) -> None:
        out(f"  ✓ {msg}")

    def warn(msg: str, fix: str) -> None:
        out(f"  ⚠ {msg}\n      fix: {fix}")

    def bad(msg: str, fix: str) -> None:
        nonlocal problems
        problems += 1
        out(f"  ✗ {msg}\n      fix: {fix}")

    out(f"Freedive {__version__} on {platform.system()} {platform.release()}, Python {sys.version.split()[0]}")

    ok("Python version")

    if platform.system() != "Windows":
        warn("Not Windows: commands will run as a dry run", "use Freedive on Windows 10 or 11")
    else:
        ok("Windows")

    try:
        cfg = Config.load()
        ok(f"Settings ({HOME / 'config.yaml'})" if (HOME / "config.yaml").exists() else "Settings: using defaults")
    except (ValueError, OSError) as exc:
        bad(f"Settings problem: {exc}", "edit or delete ~/.freedive/config.yaml")
        cfg = Config()

    rules = RuleBook.load([cfg.packs_dir])
    ok(f"{len(rules.templates)} phrases from {len(rules.packs)} pack(s)")
    for w in rules.warnings:
        warn(w, "edit that pack file")

    if _has("pyautogui"):
        ok("Windows extras (typing, hotkeys, screenshots)")
    else:
        warn("Windows extras not installed: typing, hotkeys and screenshots won't work",
             'pip install "freedive[windows]"')

    voice = [m for m in ("faster_whisper", "sounddevice", "numpy") if not _has(m)]
    if voice:
        warn(f"Voice not installed (missing {', '.join(voice)})", 'pip install "freedive[voice]"')
    else:
        ok("Voice: Whisper and microphone libraries")
        try:
            import sounddevice as sd  # noqa: PLC0415

            sd.query_devices(kind="input")
            ok("Microphone found")
        except Exception as exc:  # noqa: BLE001
            bad(f"No microphone found ({exc})", "plug in a mic and check Windows privacy settings > Microphone")
        if not _has("keyboard"):
            warn("Hold-to-talk hotkey not available", 'pip install "freedive[voice]"')

    if not cfg.ai_enabled:
        ok("AI fallback off (fully offline)")
    else:
        from freedive import llm  # noqa: PLC0415

        _, key_env, model = PROVIDERS[cfg.ai_provider]
        if key_env and not llm.get_key(cfg.ai_provider):
            bad(f"AI is set to {cfg.ai_provider} but there's no key",
                f"freedive key set {cfg.ai_provider}")
        else:
            ok(f"AI fallback: {cfg.ai_provider} ({cfg.ai_model or model})")
            if ping:
                try:
                    ok(llm.ping(cfg))
                except llm.AIError as exc:
                    bad(f"AI request failed: {exc}", "check the key, the model name and your internet")
            else:
                out("    (run 'freedive doctor --ping' to test the key with one real request)")

    out("All good." if not problems else f"{problems} problem(s) to fix.")
    return 1 if problems else 0
