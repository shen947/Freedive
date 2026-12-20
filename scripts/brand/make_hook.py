"""The launch hook: you say it, Windows does it, risky things ask first.

Renders a square video (LinkedIn) and a small GIF (README). Every reply shown is
Freedive's real message for that command (see freedive/executor.py and cli.py).

    python scripts/brand/make_hook.py out_dir
"""
import math
import subprocess
import sys
from pathlib import Path

import cairocffi as cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from brand import ACCENT, BG, CARD, DEEP, MUTED, RAISED, TEXT, TEXT2, draw_mark, keycap, rounded, set_color, text  # noqa: E402
from make_hero import check, to_surface, water  # noqa: E402

N = 1080
FPS = 30
AMBER = "#e6b85c"
DESK = (90, 236, 900, 600)          # x, y, w, h of the screen
TASKBAR = 48


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def ramp(t, a, b):
    return ease((t - a) / (b - a)) if b > a else float(t >= a)


def typed(s, t, a, b):
    return s[: int(len(s) * min(max((t - a) / (b - a), 0), 1))]


def font(ctx, size, weight="Regular", family="Geist"):
    ctx.select_font_face(family if weight == "Regular" else f"{family} {weight}",
                         cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def width(ctx, s, size, weight="Regular", family="Geist"):
    font(ctx, size, weight, family)
    return ctx.text_extents(s)[4]


# --- static layers ----------------------------------------------------------------

def background():
    img = water(N, N)
    surf = to_surface(img)
    return surf


def wallpaper(w, h):
    y = np.linspace(0, 1, h)[:, None]; x = np.linspace(0, 1, w)[None, :]
    a = np.array([19, 30, 42]) / 255; b = np.array([12, 15, 22]) / 255
    t = np.clip(0.55 * y + 0.45 * x, 0, 1)
    img = a * (1 - t[..., None]) + b * t[..., None]
    d = np.sqrt((x - 0.78) ** 2 + ((y - 0.1) * 1.3) ** 2)
    img = img + (np.clip(1 - d / 0.7, 0, 1) ** 2)[..., None] * (np.array([30, 78, 86]) / 255) * 0.6
    return to_surface(np.clip(img, 0, 1))


# --- pieces ---------------------------------------------------------------------

def taskbar(ctx, x, y, w):
    set_color(ctx, CARD, 0.92); ctx.rectangle(x, y, w, TASKBAR); ctx.fill()
    set_color(ctx, TEXT, 0.06); ctx.rectangle(x, y, w, 1); ctx.fill()
    cx = x + w / 2 - 5 * 22
    colors = [ACCENT, "#9aa8ff", "#f2c46d", "#8fd0ff", "#c9a2f0"]
    for i, c in enumerate(colors):
        bx = cx + i * 44
        rounded(ctx, bx, y + 12, 24, 24, 6); set_color(ctx, c, 0.85 if i else 1.0); ctx.fill()
    font(ctx, 15, family="Geist")
    text(ctx, "08:45", x + w - 24, y + 30, 15, TEXT2, anchor="right")


def notepad(ctx, x, y, w, h, body, caret, alpha):
    if alpha <= 0:
        return
    ctx.push_group()
    # shadow
    for i in range(10):
        rounded(ctx, x - i, y - i + 14, w + 2 * i, h + 2 * i, 14 + i)
        set_color(ctx, DEEP, 0.05); ctx.fill()
    rounded(ctx, x, y, w, h, 12); set_color(ctx, "#1d2129"); ctx.fill_preserve()
    set_color(ctx, TEXT, 0.10); ctx.set_line_width(1); ctx.stroke()
    text(ctx, "Untitled - Notepad", x + 20, y + 28, 15, TEXT2)
    # window controls
    set_color(ctx, TEXT2); ctx.set_line_width(1.3)
    cx = x + w - 110
    ctx.move_to(cx, y + 22); ctx.line_to(cx + 11, y + 22); ctx.stroke()
    ctx.rectangle(cx + 40, y + 16, 11, 11); ctx.stroke()
    ctx.move_to(cx + 80, y + 16); ctx.line_to(cx + 91, y + 27); ctx.move_to(cx + 91, y + 16); ctx.line_to(cx + 80, y + 27); ctx.stroke()
    for i, m in enumerate(["File", "Edit", "View"]):
        text(ctx, m, x + 20 + i * 60, y + 66, 15, TEXT2)
    set_color(ctx, TEXT, 0.07); ctx.rectangle(x, y + 82, w, 1); ctx.fill()
    tw = text(ctx, body, x + 24, y + 124, 24, TEXT)
    if caret:
        set_color(ctx, TEXT); ctx.rectangle(x + 26 + tw, y + 102, 2, 28); ctx.fill()
    ctx.pop_group_to_source(); ctx.paint_with_alpha(alpha)


def volume(ctx, x, y, level, alpha):
    if alpha <= 0:
        return
    w, h = 320, 76
    ctx.push_group()
    rounded(ctx, x, y, w, h, 14); set_color(ctx, "#1d2129"); ctx.fill_preserve()
    set_color(ctx, TEXT, 0.10); ctx.set_line_width(1); ctx.stroke()
    # speaker glyph
    set_color(ctx, TEXT)
    sx, sy = x + 26, y + h / 2
    ctx.move_to(sx, sy - 6); ctx.line_to(sx + 7, sy - 6); ctx.line_to(sx + 15, sy - 13)
    ctx.line_to(sx + 15, sy + 13); ctx.line_to(sx + 7, sy + 6); ctx.line_to(sx, sy + 6); ctx.close_path(); ctx.fill()
    ctx.set_line_width(2)
    for r in (8, 14):
        ctx.arc(sx + 15, sy, r, -0.7, 0.7); ctx.stroke()
    bx, bw = x + 70, 180
    rounded(ctx, bx, sy - 3, bw, 6, 3); set_color(ctx, TEXT, 0.18); ctx.fill()
    rounded(ctx, bx, sy - 3, bw * level / 100, 6, 3); set_color(ctx, ACCENT); ctx.fill()
    ctx.arc(bx + bw * level / 100, sy, 9, 0, 6.2832); set_color(ctx, ACCENT); ctx.fill()
    text(ctx, str(int(round(level))), x + w - 22, sy + 6, 17, TEXT, anchor="right")
    ctx.pop_group_to_source(); ctx.paint_with_alpha(alpha)


def confirm(ctx, cx, cy, answer, caret, alpha, scale):
    if alpha <= 0:
        return
    w, h = 560, 210
    x, y = cx - w / 2, cy - h / 2
    ctx.push_group()
    ctx.translate(cx, cy); ctx.scale(scale, scale); ctx.translate(-cx, -cy)
    for i in range(12):
        rounded(ctx, x - i, y - i + 16, w + 2 * i, h + 2 * i, 18 + i)
        set_color(ctx, DEEP, 0.05); ctx.fill()
    rounded(ctx, x, y, w, h, 16); set_color(ctx, "#1d2129"); ctx.fill_preserve()
    set_color(ctx, AMBER, 0.75); ctx.set_line_width(1.5); ctx.stroke()
    text(ctx, "?", x + 30, y + 56, 30, AMBER, weight="Medium")
    text(ctx, "Shut down the PC in 30 seconds", x + 64, y + 54, 25, TEXT, weight="Medium")
    text(ctx, "Freedive asks before anything it can't undo.", x + 64, y + 86, 17, TEXT2)
    fx, fy, fw, fh = x + 64, y + 118, w - 64 - 30, 56
    rounded(ctx, fx, fy, fw, fh, 10); set_color(ctx, DEEP); ctx.fill_preserve()
    set_color(ctx, TEXT, 0.14); ctx.set_line_width(1); ctx.stroke()
    lbl = text(ctx, "Go ahead? [y/N]:", fx + 18, fy + 36, 19, TEXT2, family="Geist Mono")
    aw = text(ctx, answer, fx + 30 + lbl, fy + 36, 19, TEXT, family="Geist Mono")
    if caret:
        set_color(ctx, TEXT); ctx.rectangle(fx + 32 + lbl + aw, fy + 17, 2, 24); ctx.fill()
    ctx.pop_group_to_source(); ctx.paint_with_alpha(alpha)


def pill(ctx, cx, y, state, said, result, t, alpha, ok_color=ACCENT):
    """state: 'listen' (waveform + what you said) or 'done' (check + reply)."""
    if alpha <= 0:
        return
    h = 68
    if state == "listen":
        tw = width(ctx, said or " ", 25)
        w = max(tw + 120, 280)
    else:
        tw = width(ctx, result, 25)
        w = tw + 104
    x = cx - w / 2
    ctx.push_group()
    rounded(ctx, x, y, w, h, h / 2); set_color(ctx, CARD, 0.96); ctx.fill_preserve()
    set_color(ctx, ACCENT if state == "listen" else TEXT, 0.35 if state == "listen" else 0.10)
    ctx.set_line_width(1.2); ctx.stroke()
    if state == "listen":
        for i in range(5):
            amp = 0.35 + 0.65 * abs(math.sin(t * 9 + i * 1.3)) * (0.6 + 0.4 * math.sin(t * 3.1 + i))
            bh = 8 + 26 * amp
            rounded(ctx, x + 26 + i * 9, y + h / 2 - bh / 2, 5, bh, 2.5)
            set_color(ctx, ACCENT); ctx.fill()
        tx = x + 86
        sw = text(ctx, said, tx, y + 43, 25, TEXT)
        if int(t * 2.4) % 2 == 0:
            set_color(ctx, ACCENT); ctx.rectangle(tx + sw + 3, y + 22, 2, 26); ctx.fill()
    else:
        if ok_color == ACCENT:
            check(ctx, x + 30, y + h / 2 + 8, 22, ACCENT)
        else:
            text(ctx, "—", x + 28, y + 43, 25, ok_color)
        text(ctx, result, x + 72, y + 43, 25, TEXT)
    ctx.pop_group_to_source(); ctx.paint_with_alpha(alpha)


def keys(ctx, cx, y, pressed, alpha):
    if alpha <= 0:
        return
    ctx.push_group()
    labels = ["Ctrl", "Alt", "Space"]
    font(ctx, 14 * 1.15, family="Geist Mono")
    ws = [max(ctx.text_extents(lb)[4] + 2 * 12 * 1.15, 36 * 1.15) for lb in labels]
    total = sum(ws) + 10 * 2 + width(ctx, "hold to talk", 18) + 22
    x = cx - total / 2
    for lb, w in zip(labels, ws):
        if pressed:
            ctx.save(); ctx.translate(0, 3)
        keycap(ctx, x, y, lb, size=1.15)
        if pressed:
            rounded(ctx, x, y, w, 36 * 1.15, 8 * 1.15); set_color(ctx, ACCENT, 0.55); ctx.set_line_width(1.5); ctx.stroke()
            ctx.restore()
        x += w + 10
    text(ctx, "hold to talk", x + 12, y + 27, 18, MUTED)
    ctx.pop_group_to_source(); ctx.paint_with_alpha(alpha)


def title(ctx, s, a):
    if a <= 0 or not s:
        return
    ctx.push_group()
    text(ctx, s, N / 2, 150, 78, TEXT, weight="Medium", anchor="center", tracking=-0.03)
    ctx.pop_group_to_source(); ctx.paint_with_alpha(a)


# --- timeline -------------------------------------------------------------------

BEATS = [  # (start, end, title)
    (0.0, 2.5, "You say it."),
    (2.5, 4.7, "Windows does it."),
    (4.7, 7.5, "Hinglish works too."),
    (7.5, 12.0, "Risky? It asks first."),
]
SAY1, SAY2, SAY3 = "open notepad and type meeting notes", "volume badhao", "shut down"
END = 12.0
TOTAL = 15.5


def frame(t, bg, wall):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, N, N)
    ctx = cairo.Context(surf)
    ctx.set_source_surface(bg, 0, 0); ctx.paint()

    scene = 1 - ramp(t, END, END + 0.4)
    if scene > 0:
        ctx.push_group()
        # titles, cross-faded
        for a, b, s in BEATS:
            al = ramp(t, a, a + 0.3) * (1 - ramp(t, b - 0.25, b))
            title(ctx, s, al)

        x, y, w, h = DESK
        for i in range(14):
            rounded(ctx, x - i, y - i + 20, w + 2 * i, h + 2 * i, 18 + i); set_color(ctx, DEEP, 0.045); ctx.fill()
        ctx.save(); rounded(ctx, x, y, w, h, 16); ctx.clip()
        ctx.set_source_surface(wall, x, y); ctx.paint()

        # Notepad
        np_a = ramp(t, 2.55, 2.9)
        sc = 0.96 + 0.04 * np_a
        ctx.save(); ctx.translate(x + 380, y + 250); ctx.scale(sc, sc); ctx.translate(-(x + 380), -(y + 250))
        notepad(ctx, x + 120, y + 70, 520, 330, typed("Meeting notes", t, 3.0, 4.0),
                3.0 <= t and int(t * 2.4) % 2 == 0, np_a)
        ctx.restore()

        # Volume flyout
        vol_a = ramp(t, 5.85, 6.15) * (1 - ramp(t, 7.4, 7.7))
        volume(ctx, x + w - 344, y + h - TASKBAR - 96, 40 + 20 * ramp(t, 6.15, 6.75), vol_a)

        # dim + confirm card
        dim = ramp(t, 8.7, 9.0) * (1 - ramp(t, 10.6, 10.9))
        if dim > 0:
            set_color(ctx, DEEP, 0.45 * dim); ctx.rectangle(x, y, w, h - TASKBAR); ctx.fill()
        ans = typed("n", t, 9.7, 9.9)
        confirm(ctx, x + w / 2, y + h / 2 - 30, ans, t >= 9.0 and int(t * 2.4) % 2 == 0, dim, 0.97 + 0.03 * dim)

        taskbar(ctx, x, y + h - TASKBAR, w)
        ctx.restore()
        rounded(ctx, x, y, w, h, 16); set_color(ctx, TEXT, 0.10); ctx.set_line_width(1); ctx.stroke()

        # pill and keys under the screen
        py = y + h + 28
        steps = [
            (0.35, 2.35, 2.45, 4.6, SAY1, "Opening Notepad, typed 13 characters", ACCENT),
            (4.9, 5.75, 5.85, 7.4, SAY2, "Volume up", ACCENT),
            (7.75, 8.45, 8.6, 11.9, SAY3, "Okay, not doing that.", MUTED),
        ]
        talking = False
        for a, b, done_at, end, said, reply, color in steps:
            if a <= t < done_at:
                talking = t < b + 0.05
                al = ramp(t, a - 0.15, a + 0.1)
                pill(ctx, N / 2, py, "listen", typed(said, t, a + 0.1, b), "", t, al)
            elif done_at <= t < end:
                show = (t >= 10.3) if said == SAY3 else True
                if said == SAY3 and not show:
                    pill(ctx, N / 2, py, "listen", said, "", t, 1.0)
                else:
                    al = ramp(t, done_at if said != SAY3 else 10.3, (done_at if said != SAY3 else 10.3) + 0.2) * (1 - ramp(t, end - 0.25, end))
                    pill(ctx, N / 2, py, "done", "", reply, t, al, color)
        keys(ctx, N / 2, py + 96, talking, 1.0)
        ctx.pop_group_to_source(); ctx.paint_with_alpha(scene)

    end = ramp(t, END + 0.45, END + 0.95)
    if end > 0:
        ctx.push_group()
        draw_mark(ctx, N / 2 - 232, 404, 96)
        text(ctx, "Freedive", N / 2 - 120, 482, 96, TEXT, weight="Medium", tracking=-0.03)
        text(ctx, "Voice control for Windows.", N / 2, 590, 34, TEXT, anchor="center")
        text(ctx, "Runs offline. Asks before anything risky. Free.", N / 2, 638, 26, TEXT2, anchor="center")
        rounded(ctx, N / 2 - 250, 712, 500, 60, 12); set_color(ctx, CARD); ctx.fill_preserve()
        set_color(ctx, TEXT, 0.10); ctx.set_line_width(1); ctx.stroke()
        text(ctx, "github.com/shen947/Freedive", N / 2, 751, 22, ACCENT, family="Geist Mono", anchor="center")
        ctx.pop_group_to_source(); ctx.paint_with_alpha(end)
    return surf


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    bg, wall = background(), wallpaper(DESK[2], DESK[3])
    frames = out / "frames"; frames.mkdir(exist_ok=True)
    n = int(TOTAL * FPS)
    only = [float(a) for a in sys.argv[2:]]
    times = only or [i / FPS for i in range(n)]
    for i, t in enumerate(times):
        frame(t, bg, wall).write_to_png(str(frames / f"f{i:04d}.png"))
    if only:
        return
    mp4 = out / "freedive-hook.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(frames / "f%04d.png"),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(mp4)], check=True)
    gif = out / "freedive-hook.gif"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-vf",
                    "fps=15,scale=600:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                    str(gif)], check=True)
    print(mp4, gif)


if __name__ == "__main__":
    main(sys.argv[1])
