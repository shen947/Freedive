"""Demo GIF in the Freedive brand. Replies are the exact strings Freedive printed on Windows in CI."""
import sys; sys.path.insert(0, __import__("os").path.dirname(__file__))
import cairocffi as cairo
import numpy as np
from brand import *
from make_hero import check, chevron
from PIL import Image

W, H, S = 1200, 660, 1.0
SCRIPT = [
    ("open notepad and type meeting notes", [("ok", "Opening Notepad"), ("ok", "Typed 13 characters")]),
    ("play lo-fi beats on youtube", [("ok", "Opening YouTube results for lo fi beats")]),
    ("turn the volume down", [("ok", "Volume down")]),
    ("#", "Hinglish works too"),
    ("chrome kholo", [("ok", "Opening Chrome")]),
    ("shut down", [("ask", "shutdown \u2014 shut down the pc in 30 seconds"), ("q", "Go ahead? [y/N] haan/nahi: n"),
                   ("skip", "Okay, not doing that.")]),
]
LH = 40; X0 = 56; TOP = 104; FS = 21

def frame(lines, typing=None, cursor=True):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    set_color(ctx, DEEP); ctx.paint()
    rounded(ctx, 16, 16, W - 32, H - 32, 16); set_color(ctx, CARD); ctx.fill_preserve()
    set_color(ctx, TEXT, 0.09); ctx.set_line_width(1.2); ctx.stroke()
    for i in range(3):
        ctx.arc(46 + i * 20, 46, 5.5, 0, 6.2832); set_color(ctx, TEXT, 0.16); ctx.fill()
    draw_mark(ctx, W / 2 - 62, 33, 22)
    text(ctx, "freedive", W / 2 - 40, 52, 17, TEXT2, family="Geist Mono")
    text(ctx, "Windows", W - 48, 52, 15, MUTED, family="Geist Mono", anchor="right")
    ctx.move_to(16, 76); ctx.line_to(W - 16, 76); set_color(ctx, TEXT, 0.07); ctx.stroke()
    shown = lines + ([("p", typing)] if typing is not None else [])
    shown = shown[-int((H - TOP - 30) / LH):]
    y = TOP + 10
    for kind, s in shown:
        if kind == "p":
            chevron(ctx, X0, y - 2, FS, ACCENT); text(ctx, s, X0 + 32, y, FS, TEXT, family="Geist Mono")
            if cursor and s is typing:
                w = ctx.text_extents(s)[4] if s else 0
                ctx.select_font_face("Geist Mono", 0, 0); ctx.set_font_size(FS); w = ctx.text_extents(s)[4]
                ctx.rectangle(X0 + 34 + w, y - FS * 0.82, 10, FS * 1.0); set_color(ctx, TEXT, 0.85); ctx.fill()
        elif kind == "#":
            text(ctx, "# " + s, X0, y, FS * 0.92, MUTED, family="Geist Mono")
        elif kind == "ok":
            check(ctx, X0 + 32, y - 2, FS, ACCENT); text(ctx, s, X0 + 62, y, FS * 0.94, TEXT2, family="Geist Mono")
        elif kind == "ask":
            text(ctx, "?", X0 + 34, y, FS, "#e6b85c", family="Geist Mono")
            text(ctx, s, X0 + 62, y, FS * 0.94, "#e6c98c", family="Geist Mono")
        elif kind == "q":
            text(ctx, s, X0 + 62, y, FS * 0.94, TEXT, family="Geist Mono")
        elif kind == "skip":
            ctx.move_to(X0 + 33, y - 7); ctx.line_to(X0 + 47, y - 7); set_color(ctx, MUTED); ctx.set_line_width(2.2); ctx.stroke()
            text(ctx, s, X0 + 62, y, FS * 0.94, MUTED, family="Geist Mono")
        y += LH
    buf = np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4)
    return Image.fromarray(buf[..., [2, 1, 0]].copy())

frames, durs, lines = [], [], []
for cmd, out in SCRIPT:
    if cmd == "#":
        lines.append(("#", out)); frames.append(frame(lines, "", True)); durs.append(500); continue
    for i in range(0, len(cmd) + 1, 2):
        frames.append(frame(lines, cmd[:i])); durs.append(40)
    frames.append(frame(lines, cmd)); durs.append(380)
    lines.append(("p", cmd))
    for kind, s in out:
        lines.append((kind, s)); frames.append(frame(lines, None, False)); durs.append(700 if kind == "q" else 340)
    frames.append(frame(lines, None, False)); durs.append(800)
frames.append(frame(lines, "")); durs.append(2600)
pal = frames[-1].quantize(colors=64, method=Image.Quantize.MEDIANCUT)
q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
q[0].save(sys.argv[1], save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=False)

print(len(frames), "frames")
