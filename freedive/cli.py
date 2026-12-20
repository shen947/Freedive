"""Command line: `freedive`, `freedive "chrome kholo"`, `freedive --voice`."""

from __future__ import annotations

import argparse
import sys

from freedive import __version__
from freedive.actions import Action, strip_control
from freedive.config import HOME, Config
from freedive.core import Freedive, Outcome
from freedive.rules import RuleBook
from freedive.safety import CONFIRM_WORDS

ICONS = {"done": "✓", "skipped": "–", "blocked": "✗", "failed": "!"}
YES = CONFIRM_WORDS


def _print(text: str = "") -> None:
    try:
        print(text, flush=True)
    except UnicodeEncodeError:  # old Windows consoles
        print(text.encode("ascii", "replace").decode(), flush=True)


def _ask(question: str) -> bool:
    # Confirmations are always typed, never spoken: a video or song playing
    # nearby can't say "yes" for you.
    try:
        return input(f"    {question} [y/N]: ").strip().lower() in YES
    except (EOFError, KeyboardInterrupt):
        _print()
        return False


def ask_yes_no(action: Action, reason: str) -> bool:
    _print(f"  ? {action.human()}")
    reason = strip_control(reason)
    if reason and reason != action.spec.description.lower():
        _print(f"    Asking because {reason}.")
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
        _print("  no phrase matched, so the AI planned this")
    if outcome.say:
        _print(f"  {outcome.say}")
    if outcome.suggestions:
        _print("  Did you mean: " + " | ".join(outcome.suggestions))
    elif outcome.route == "none" and not outcome.steps and "AI" not in outcome.say:
        _print("  Run 'freedive phrases' to see every command, or turn on the AI fallback ('freedive init').")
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
    _print(f"Freedive {__version__}. Type a command, like 'open chrome'. 'help' for examples, 'exit' to quit.")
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
            _print("   Didn't catch that. Hold the keys a little longer and try again.")
            continue
        _print(f"   heard: {strip_control(heard)}")
        show(app.handle(heard, ask_yes_no, ask_plan), explain, speaker)


def bar_mode(app: Freedive, explain: bool, speaker: Speaker, voice: bool, use_hotkey: bool) -> int:
    """The Freedive bar: a small window near the bottom of the screen.

    Without --voice you type commands into it. With --voice --hotkey it appears
    while you talk and shows what happened. Either way, risky steps show a card
    that needs a typed yes.
    """
    from freedive.bar import Bar, available  # noqa: PLC0415

    if not available():
        _print("Can't open the Freedive bar here (it needs Tkinter, which comes with Python from python.org, "
               "and a screen). Using the terminal instead.")
        return voice_loop(app, explain, speaker, use_hotkey) if voice else repl(app, explain, speaker)

    bar = Bar(typing=not voice)

    def confirm(action: Action, reason: str) -> bool:
        reason = strip_control(reason)
        why = f"Asking because {reason}." if reason and reason != action.spec.description.lower() else ""
        _print(f"  ? {action.human()}  (answer in the Freedive bar)")
        return bar.ask(action.human(), why)

    def approve_plan(actions: list[Action], say: str) -> bool:
        _print("  AI plan shown in the Freedive bar")
        return bar.ask("Run the AI's plan?", strip_control(say), [a.describe() for a in actions])

    def run_text(text: str) -> None:
        if text.lower() in {"exit", "quit", "bye", "band karo freedive"}:
            bar.close()
            return
        _print(f"freedive> {strip_control(text)}")
        outcome = app.handle(text, confirm, approve_plan)
        show(outcome, explain, speaker)
        bar.outcome(outcome)

    bar.on_command = run_text
    _warnings(app)

    if voice:  # pragma: no cover - needs a microphone and a real keyboard hook
        from freedive.voice import Listener, VoiceUnavailable, hold_to_talk  # noqa: PLC0415

        try:
            _print(f"Loading Whisper ({app.cfg.whisper_model})... the first run downloads the model.")
            listener = Listener(app.cfg.whisper_model)
        except VoiceUnavailable as exc:
            _print(str(exc))
            return 1
        if not use_hotkey:
            _print("The bar listens with a hotkey; add --hotkey.")
            return 2

        def listen_forever() -> None:
            _print(f"Hold {app.cfg.hotkey} and talk; let go when you're done. Ctrl+C here to quit.")
            try:
                while True:
                    heard = hold_to_talk(listener, app.cfg.hotkey, on_start=bar.listening)
                    if not heard:
                        bar.message("Didn't catch that. Hold the keys a little longer.")
                        continue
                    bar.working(heard)
                    run_text(heard)
            except VoiceUnavailable as exc:
                _print(str(exc))
            finally:
                bar.close()

        import threading  # noqa: PLC0415

        threading.Thread(target=listen_forever, daemon=True).start()
    else:
        _print("Freedive bar is open at the bottom of your screen. Type 'exit' in it, or Ctrl+C here, to quit.")
    try:
        bar.run()
    except KeyboardInterrupt:
        pass
    return 0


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


def manage_key(words: list[str]) -> int:
    """freedive key set openai | freedive key remove openai"""
    from freedive.config import PROVIDERS  # noqa: PLC0415

    if len(words) != 2 or words[0] not in ("set", "remove") or words[1] not in PROVIDERS:
        _print(f"Usage: freedive key set|remove <{'|'.join(p for p in PROVIDERS if PROVIDERS[p][1])}>")
        return 2
    action, provider = words
    if not PROVIDERS[provider][1]:
        _print(f"{provider} doesn't need a key.")
        return 0
    try:
        import keyring  # noqa: PLC0415
    except ImportError:
        _print('Saving keys needs: pip install "freedive[windows]"  (or use an environment variable)')
        return 1
    from freedive.llm import KEYRING_SERVICE  # noqa: PLC0415

    if action == "remove":
        try:
            keyring.delete_password(KEYRING_SERVICE, provider)
        except Exception:  # noqa: BLE001 - keyring raises different errors per platform
            _print(f"No saved {provider} key to remove.")
            return 0
        _print(f"Removed the {provider} key.")
        return 0
    import getpass  # noqa: PLC0415

    secret = getpass.getpass(f"Paste your {provider} key (hidden): ").strip()
    if not secret:
        _print("No key entered.")
        return 1
    keyring.set_password(KEYRING_SERVICE, provider, secret)
    _print("Saved in Windows Credential Manager (not in any file). Test it with: freedive doctor --ping")
    return 0


def _utf8_output() -> None:
    # Windows uses a legacy code page when output is piped; keep ✓ and — readable.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _utf8_output()
    parser = argparse.ArgumentParser(
        prog="freedive",
        description="Control Windows with your voice or by typing. English first; Hinglish built in.",
        epilog='Commands: init, doctor [--ping], phrases, history, key set|remove <provider>. '
        'Example: freedive "chrome kholo"',
    )
    parser.add_argument("command", nargs="*", help='e.g. "chrome kholo" or "volume badhao"')
    parser.add_argument("--voice", action="store_true", help="talk instead of typing (local Whisper)")
    parser.add_argument("--hotkey", action="store_true", help="with --voice: hold a key combo to talk")
    parser.add_argument("--speak", action="store_true", help="say replies out loud")
    parser.add_argument("--bar", action="store_true",
                        help="use the Freedive bar, a small window near the bottom of the screen")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen, do nothing")
    parser.add_argument("--explain", action="store_true", help="show which rule matched")
    parser.add_argument("--yes", action="store_true", help="skip confirmations for this one command (careful)")
    parser.add_argument("--ping", action="store_true", help="with doctor: make one real AI request to test your key")
    parser.add_argument("--version", action="version", version=f"freedive {__version__}")
    args = parser.parse_args(argv)

    words = args.command
    if words and words[0] == "init":
        path = Config.write_template()
        _print(f"Settings: {path}\nYour own phrase packs go in: {HOME / 'packs'}")
        return 0
    if words and words[0] == "doctor":
        from freedive.doctor import run_doctor  # noqa: PLC0415

        return run_doctor(_print, ping="--ping" in words or args.ping)
    if words and words[0] == "key":
        return manage_key(words[1:])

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

    if args.bar:
        return bar_mode(app, args.explain, speaker, args.voice, args.hotkey)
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
