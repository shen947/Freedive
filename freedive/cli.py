"""Command line: `freedive`, `freedive "chrome kholo"`, `freedive --voice`."""

from __future__ import annotations

import argparse
import sys

from freedive import __version__
from freedive.actions import Action, strip_control
from freedive.config import HOME, Config
from freedive.core import Freedive, Outcome
from freedive.rules import RuleBook

ICONS = {"done": "✓", "skipped": "–", "blocked": "✗", "failed": "!"}
YES = {"y", "yes", "haan", "ha", "han", "haa", "ok", "kar do", "karo"}


def _print(text: str = "") -> None:
    try:
        print(text, flush=True)
    except UnicodeEncodeError:  # old Windows consoles
        print(text.encode("ascii", "replace").decode(), flush=True)


def _ask(question: str) -> bool:
    # Confirmations are always typed, never spoken: a video or song playing
    # nearby can't say "yes" for you.
    try:
        return input(f"    {question} [y/N] haan/nahi: ").strip().lower() in YES
    except (EOFError, KeyboardInterrupt):
        _print()
        return False


def ask_yes_no(action: Action, reason: str) -> bool:
    _print(f"  ? {action.describe()} — {strip_control(reason)}")
    return _ask("Go ahead?")


def ask_plan(actions: list[Action], say: str) -> bool:
    _print("  AI plan" + (f" ({strip_control(say)})" if say else "") + ":")
    for i, action in enumerate(actions, 1):
        _print(f"    {i}. {action.describe()}")
    return _ask("Run this plan?")


class Speaker:
    def __init__(self, enabled: bool):
        self.engine = None
        if enabled:
            try:
                import pyttsx3  # noqa: PLC0415

                self.engine = pyttsx3.init()
            except Exception:  # noqa: BLE001 - speech is optional
                _print('  (spoken replies need: pip install "freedive[voice]")')

    def say(self, text: str) -> None:
        if self.engine and text:
            self.engine.say(text)
            self.engine.runAndWait()


def show(outcome: Outcome, explain: bool = False, speaker: Speaker | None = None) -> None:
    if explain and outcome.match:
        m = outcome.match
        src = " from your pack" if m.action.source == "pack" else ""
        _print(f"  rule{src}: {m.intent}  ({m.how}, score {m.score:.0f})  phrase: {m.template!r}")
    elif explain and outcome.route == "ai":
        _print("  route: AI fallback")
    if outcome.say:
        _print(f"  {outcome.say}")
    if outcome.suggestions:
        _print("  Did you mean: " + " | ".join(outcome.suggestions))
    elif outcome.route == "none" and not outcome.steps and "AI" not in outcome.say:
        _print("  Try 'freedive phrases', add it to a pack, or turn on the AI fallback.")
    for step in outcome.steps:
        _print(f"  {ICONS.get(step.status, '?')} {step.message}")
    if speaker:
        spoken = outcome.steps[-1].message if outcome.steps else outcome.say
        if not spoken.startswith("[dry run]"):
            speaker.say(spoken)


def _warnings(app: Freedive) -> None:
    for warning in app.rules.warnings:
        _print(f"  ⚠ {warning}")


def repl(app: Freedive, explain: bool, speaker: Speaker) -> int:
    _print(f"Freedive {__version__}. Type a command in English or Hinglish. 'exit' to quit, 'help' for examples.")
    _warnings(app)
    while True:
        try:
            line = input("freedive> ").strip()
        except (EOFError, KeyboardInterrupt):
            _print()
            return 0
        if not line:
            continue
        if line.lower() in {"exit", "quit", "bye", "band karo freedive"}:
            return 0
        if line.lower() in {"help", "phrases"}:
            list_phrases(app.rules, limit=3)
            continue
        show(app.handle(line, ask_yes_no, ask_plan), explain, speaker)


def voice_loop(app: Freedive, explain: bool, speaker: Speaker, use_hotkey: bool) -> int:
    from freedive.voice import Listener, VoiceUnavailable, hold_to_talk  # noqa: PLC0415

    try:
        _print(f"Loading Whisper ({app.cfg.whisper_model})... the first run downloads the model.")
        listener = Listener(app.cfg.whisper_model)
    except VoiceUnavailable as exc:
        _print(str(exc))
        return 1
    _warnings(app)
    if use_hotkey:
        _print(f"Hold {app.cfg.hotkey} and talk; let go when you're done. Ctrl+C to quit.")
    else:
        _print("Press Enter to start talking, Enter again to stop. Ctrl+C to quit.")
    while True:
        try:
            if use_hotkey:
                heard = hold_to_talk(listener, app.cfg.hotkey)
            else:
                input("🎙  ready ")
                _print("   listening... (Enter to stop)")
                heard = listener.listen_once(input)
        except VoiceUnavailable as exc:
            _print(str(exc))
            return 1
        except (EOFError, KeyboardInterrupt):
            _print()
            return 0
        if not heard:
            _print("   didn't catch that")
            continue
        _print(f"   heard: {strip_control(heard)}")
        show(app.handle(heard, ask_yes_no, ask_plan), explain, speaker)


def list_phrases(rules: RuleBook, limit: int | None = None) -> None:
    for intent, phrases in rules.examples().items():
        shown = phrases[:limit] if limit else phrases
        _print(f"{intent:18} " + " | ".join(shown))


def show_history(cfg: Config, last: int = 20) -> int:
    from freedive import history  # noqa: PLC0415

    entries = history.read(cfg.history_path, last)
    if not entries:
        _print("No history yet." if cfg.history else "History is turned off in your settings.")
        return 0
    for e in entries:
        steps = ", ".join(f"{s['action']}:{s['status']}" for s in e.get("steps", [])) or "-"
        _print(f"{e.get('time', '?')}  [{e.get('route', '?'):4}] {e.get('said', '')!r} -> {steps}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="freedive",
        description="Talk to your PC in English or Hinglish.",
        epilog="Commands: init, phrases, history, doctor. Example: freedive \"chrome kholo\"",
    )
    parser.add_argument("command", nargs="*", help='e.g. "chrome kholo" or "volume badhao"')
    parser.add_argument("--voice", action="store_true", help="talk instead of typing (local Whisper)")
    parser.add_argument("--hotkey", action="store_true", help="with --voice: hold a key combo to talk")
    parser.add_argument("--speak", action="store_true", help="say replies out loud")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen, do nothing")
    parser.add_argument("--explain", action="store_true", help="show which rule matched")
    parser.add_argument("--yes", action="store_true", help="skip confirmations for this one command (careful)")
    parser.add_argument("--version", action="version", version=f"freedive {__version__}")
    args = parser.parse_args(argv)

    words = args.command
    if words and words[0] == "init":
        path = Config.write_template()
        _print(f"Settings: {path}\nYour own phrase packs go in: {HOME / 'packs'}")
        return 0
    if words and words[0] == "doctor":
        from freedive.doctor import run_doctor  # noqa: PLC0415

        return run_doctor(_print)

    try:
        cfg = Config.load()
    except (ValueError, OSError) as exc:
        _print(f"Settings problem: {exc}\nFix ~/.freedive/config.yaml, or delete it to use the defaults.")
        return 2

    if words and words[0] == "phrases":
        rules = RuleBook.load([cfg.packs_dir])
        list_phrases(rules)
        for warning in rules.warnings:
            _print(f"⚠ {warning}")
        return 0
    if words and words[0] == "history":
        return show_history(cfg)

    app = Freedive(cfg, dry_run=args.dry_run)
    speaker = Speaker(args.speak or cfg.speak)

    if args.voice:
        return voice_loop(app, args.explain, speaker, args.hotkey)
    if words:
        confirm = (lambda a, r: True) if args.yes else ask_yes_no
        plan_ok = (lambda a, s: True) if args.yes else ask_plan
        _warnings(app)
        outcome = app.handle(" ".join(words), confirm, plan_ok)
        show(outcome, args.explain, speaker)
        return 0 if outcome.ok else 1
    return repl(app, args.explain, speaker)


if __name__ == "__main__":
    sys.exit(main())
