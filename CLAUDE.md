# Freedive

Voice and text control for Windows. Python 3.10+, no web stack. English-first; phrase packs add languages (Hinglish ships built in).

## Layout

- `freedive/rules.py` matches what the user said against YAML packs in `freedive/packs/`. Fixed phrases beat slot phrases; fuzzy only for slot-free phrases; `match_steps` splits "X and Y" only when every part is known.
- `freedive/normalize.py` folds spellings, fillers, Devanagari and look-alike characters before matching.
- `freedive/actions.py` is the fixed catalog. Nothing outside it can run.
- `freedive/safety.py` (SafetyGate) checks every action from rules, packs and the AI. `freedive/executor.py` runs them; `WindowsExecutor` is the real one, `DryRunExecutor` is used off Windows and in tests.
- `freedive/controls.py` handles click-by-name (Windows UI Automation). Control names are untrusted data.
- `freedive/llm.py` is the optional AI fallback (user's own key).
- `freedive/bar.py` is the Freedive bar (Tkinter). The window runs on the main thread; work runs on a worker thread and talks to it through `Bar.q`. Its confirmations are typed, like the terminal's.

## Commands

```bash
pip install -e ".[dev]"
pytest -q            # must pass
ruff check .         # must be clean
freedive --dry-run --explain "open chrome"
```

Real Windows behaviour is tested by the `windows-real` CI job (`scripts/windows-smoke-test.ps1`).

## Rules that must not be broken

- Anything that sends, pays, submits, deletes, buys, closes apps, shuts down or can lose work is `risky=True` in the catalog and needs a typed yes.
- The AI never receives screenshots, window titles, control names, file contents or history. Only the user's words and the action catalog.
- Never launch through a shell. Apps open via `os.startfile`; subprocess calls take argument lists.
- Arguments with control or zero-width characters are rejected (`actions.validate`).
- User packs can add phrases but must not override built-in ones.
- History never stores typed text or private commands.
- Every safety fix gets a regression test in `tests/test_safety_and_core.py`.
- Docs (README, SECURITY.md, PRIVACY.md) must match what the code does. Update them in the same commit.

## Conventions

- Plain, specific user-facing messages; no exclamation marks.
- New phrases need a test line in `tests/test_rules.py`, then `python scripts/site/build_data.py` to refresh the website data (`tests/test_site.py` checks it).
- The website is `docs/` (GitHub Pages, plain HTML and CSS). Its copy must match the code like the other docs.
- Commits end with `Co-Authored-By: Claude <noreply@anthropic.com>` when Claude helped.
