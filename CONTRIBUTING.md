# Contributing to Freedive

The easiest and most useful way to help: **teach Freedive how people actually talk.**

## Add phrases (no coding needed)

1. Open `freedive/packs/core.yaml`.
2. Find the intent (for example `volume_up`) and add your phrase under `en:` or `hinglish:`.
3. Write Hinglish in Roman letters, lowercase, the way you'd type it on WhatsApp.
4. Use `{app}`, `{query}` or `{text}` for the part that changes: `"{app} chalu karo"`.
5. Add a line for it in `tests/test_rules.py` so it stays working.
6. Run `python scripts/site/build_data.py` so the website's command box knows it too (a test checks this).
6. Run `pytest` and open a pull request.

You don't need every spelling. `freedive/normalize.py` already turns *khol do*, *open karo* and *kolo* into *kholo*. If a common spelling isn't handled, add it to `WORD_VARIANTS` or `PHRASE_VARIANTS` there.

## New languages

A new pack file (`freedive/packs/marathi.yaml`, say) with the same format is enough to start. Keep one language per pack so people can turn them on and off.

## New actions

Actions live in `freedive/actions.py` (the catalog) and `freedive/executor.py` (how they run on Windows). A new action needs:

- a catalog entry, with `risky=True` if it sends, pays, deletes or can lose work,
- a `do_<name>` method on `WindowsExecutor`,
- phrases in a pack, and tests.

## Ground rules

- Safety first: anything that can send, pay, delete or lose work must be `risky=True`.
- The AI fallback must never get screenshots, window titles or file contents.
- Keep the core install small: heavy libraries go in optional extras.

## Running tests

```bash
pip install -e ".[dev]"
pytest
```

Tests run in dry-run mode, so they work on any OS.
