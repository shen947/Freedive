"""Comparison card for the README and social posts: Freedive, Freefall, OpenAI Skydive.

Facts only, from each project's own pages as of December 2026.
    python scripts/brand/make_compare.py assets/freedive-compare.png
"""
import sys
from pathlib import Path

import cairocffi as cairo

sys.path.insert(0, str(Path(__file__).parent))
from brand import ACCENT, BG, CARD, MUTED, TEXT, TEXT2, draw_mark, rounded, set_color, text  # noqa: E402
from make_hero import check  # noqa: E402

W, H = 1600, 1040
ROWS = [
    ("Works with no AI key", "200+ everyday commands", "A handful of instant commands", "No"),
    ("Your screen", "Never sent anywhere", "Streamed to the model you pick", "Sent to OpenAI"),
    ("Windows", "Built for it, tested on Windows", "Preview", "Yes"),
    ("Hinglish with no AI", "Built in, Roman or Devanagari", "No", "No"),
    ("What it can do", "28 fixed actions, click by name", "Anything on screen", "Anything on screen"),
    ("Price", "Free", "Free, you pay for the model", "ChatGPT Pro, from $100 a month"),
]
COLS = ["Freedive", "Freefall", "OpenAI Skydive"]


def wrap(ctx, s, size, maxw):
    ctx.set_font_size(size)
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if ctx.text_extents(trial)[4] > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = trial
    lines.append(cur)
    return lines


def main(path):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    set_color(ctx, BG); ctx.paint()
    text(ctx, "How Freedive compares", 96, 150, 64, TEXT, weight="Medium", tracking=-0.03)
    text(ctx, "Freedive does fewer things, on your PC, without watching your screen.", 98, 206, 26, TEXT2)

    x0, xs = 96, [470, 900, 1260]
    top, rh = 290, 100
    # highlighted Freedive column
    rounded(ctx, xs[0] - 32, top - 40, 410, 60 + rh * len(ROWS) + 20, 18)
    set_color(ctx, CARD); ctx.fill_preserve(); set_color(ctx, ACCENT, 0.45); ctx.set_line_width(1.5); ctx.stroke()
    draw_mark(ctx, xs[0] - 6, top - 22, 34)
    text(ctx, COLS[0], xs[0] + 32, top + 8, 28, TEXT, weight="Medium")
    for i, c in enumerate(COLS[1:], 1):
        text(ctx, c, xs[i], top + 8, 26, TEXT2, weight="Medium")
    ctx.select_font_face("Geist", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    for r, row in enumerate(ROWS):
        y = top + 60 + r * rh
        if r:
            set_color(ctx, TEXT, 0.08); ctx.rectangle(x0, y - 8, W - 2 * x0, 1); ctx.fill()
        text(ctx, row[0], x0, y + 40, 22, TEXT, weight="Medium")
        for i, cell in enumerate(row[1:]):
            cx = xs[i] + (34 if i == 0 else 0)
            ctx.select_font_face("Geist", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            lines = wrap(ctx, cell, 22, 330 if i == 0 else 300)
            ly = y + 40 - (len(lines) - 1) * 14
            if i == 0:
                check(ctx, xs[0], ly - 2, 20, ACCENT)
            for k, ln in enumerate(lines):
                text(ctx, ln, cx, ly + k * 28, 22, TEXT if i == 0 else TEXT2)
    text(ctx, "As of December 2026, from each project's own pages. Freedive is independent and not affiliated "
              "with OpenAI or Freefall.", 96, H - 48, 17, MUTED)
    surf.write_to_png(path)


if __name__ == "__main__":
    main(sys.argv[1])
