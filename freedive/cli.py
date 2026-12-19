"""Command line: `freedive`, `freedive "chrome kholo"`, `freedive --voice`."""

from __future__ import annotations

import argparse
import sys

from freedive import __version__
from freedive.actions import Action
from freedive.config import HOME, Config
from freedive.core import Freedive, Outcome
from freedive.rules import RuleBook

ICONS = {"done": "✓", "skipped": "–", "blocked": "✗", "failed": "!"}


def _print(text: str = "") -> None:
    try:
        print(text)
    except UnicodeEncodeError:  # old Windows consoles
        print(text.encode("ascii", "replace").decode())


def ask_yes_no(action: Action, reason: str) -> bool:
    _print(f"  ? {action.describe()} — {reason}")
    try:
        answer = input("    Go ahead? [y/N] haan/nahi: ").strip().lower()
    except EOFError:
        return False
    return answer in {"y", "yes", "haan", "ha", "han", "ok", "kar do", "karo"}


def show(outcome: Outcome, explain: bool = False) -> None:
    if explain and outcome.match:
        m = outcome.match
        _print(f"  rule: {m.intent}  ({m.how}, score {m.score:.0f})  phrase: {m.template!r}")
    elif explain and outcome.route == "ai":
        _print("  route: AI fallback")
    if outcome.say:
        _print(f"  {outcome.say}")
    for step in outcome.steps:
        _print(f"  {ICONS.get(step.status, '?')} {step.message}")


def repl(app: Freedive, explain: bool) -> int:
    _print(f"Freedive {__version__}. Type a command in English or Hinglish. 'exit' to quit, 'help' for examples.")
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
        show(app.handle(line, ask_yes_no), explain)


def voice_loop(app: Freedive, explain: bool) -> int:
    from freedive.voice import Listener, VoiceUnavailable  # noqa: PLC0415

    try:
        _print(f"Loading Whisper ({app.cfg.whisper_model})... first run downloads the model.")
        listener = Listener(app.cfg.whisper_model)
    except VoiceUnavailable as exc:
        _print(str(exc))
        return 1
    _print("Press Enter to start talking, Enter again to stop. Ctrl+C to quit.")
    while True:
        try:
            input("🎙  ready ")
            _print("   listening... (Enter to stop)")
            heard = listener.listen_once(lambda: input())
        except (EOFError, KeyboardInterrupt):
            _print()
            return 0
        if not heard:
            _print("   didn't catch that")
            continue
        _print(f"   heard: {heard}")
        show(app.handle(heard, ask_yes_no), explain)


def list_phrases(rules: RuleBook, limit: int | None = None) -> None:
    for intent, phrases in rules.examples().items():
        shown = phrases[:limit] if limit else phrases
        _print(f"{intent:18} " + " | ".join(shown))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="freedive", description="Talk to your PC in English or Hinglish.")
    parser.add_argument("command", nargs="*", help='e.g. "chrome kholo" or "volume badhao"')
    parser.add_argument("--voice", action="store_true", help="push-to-talk with local Whisper")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen, do nothing")
    parser.add_argument("--explain", action="store_true", help="show which rule matched")
    parser.add_argument("--yes", action="store_true", help="skip confirmations (careful)")
    parser.add_argument("--version", action="version", version=f"freedive {__version__}")
    args = parser.parse_args(argv)

    words = args.command
    if words and words[0] == "init":
        path = Config.write_template()
        _print(f"Settings: {path}\nYour own phrase packs go in: {HOME / 'packs'}")
        return 0
    if words and words[0] == "phrases":
        list_phrases(RuleBook.load([Config.load().packs_dir]))
        return 0

    try:
        cfg = Config.load()
    except ValueError as exc:
        _print(f"Config problem: {exc}")
        return 2
    app = Freedive(cfg, dry_run=args.dry_run)

    if args.voice:
        return voice_loop(app, args.explain)
    if words:
        confirm = (lambda a, r: True) if args.yes else ask_yes_no
        outcome = app.handle(" ".join(words), confirm)
        show(outcome, args.explain)
        return 0 if outcome.ok else 1
    return repl(app, args.explain)


if __name__ == "__main__":
    sys.exit(main())
