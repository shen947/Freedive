---
name: add-phrase
description: Add new English or other-language phrases to a Freedive phrase pack with tests. Use when someone asks to teach Freedive a phrase or fixes a "Teach a phrase" issue.
---

1. Find the intent in `freedive/packs/core.yaml` (or the language's pack). Run `freedive --dry-run --explain "<phrase>"` first: if it already matches, stop and say so.
2. Add the phrase in its most common spelling. Use `{app}`, `{query}` or `{text}` for the part that changes. Don't add spelling variants that `freedive/normalize.py` already folds; add a missing common spelling to `WORD_VARIANTS` or `PHRASE_VARIANTS` instead.
3. Never map a phrase to a risky action unless the phrase clearly asks for it.
4. Add a line to the parametrized `test_matches` in `tests/test_rules.py`, and check the phrase doesn't steal an existing one (`freedive --dry-run --explain` on 3 neighbouring phrases).
5. Run `python scripts/site/build_data.py` to refresh `docs/data.js`.
5. Run `pytest -q` and `ruff check .`. Both must pass.
