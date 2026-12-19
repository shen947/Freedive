# Brand assets

Everything in `assets/` is drawn in code, so it can be rebuilt and changed.

- Palette: ink-blue neutrals (`#0b0d14` page, `#11141c` card) with one sea-glass accent `#8fe3d2`. No gradients between hues, no glow.
- Type: [Geist](https://vercel.com/font) for text, Geist Mono for commands and labels.
- Signature: keycaps for the hold-to-talk hotkey, and commands hung on a freediver's depth line.

```bash
pip install cairocffi numpy pillow   # and install the Geist fonts
python scripts/brand/make_logo.py assets
python scripts/brand/make_hero.py /tmp/hero.png 2560 1280
python scripts/brand/make_demo.py assets/demo.gif
```

The demo GIF shows the exact replies Freedive printed on Windows in CI (see the `windows-real` job).
