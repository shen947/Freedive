"""Freedive hero: deep water, light shafts, a dive line with commands as depth tags."""
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))
import cairocffi as cairo
import numpy as np
from brand import *


def water(W, H):
    """Ink-blue water, lighter toward the surface on the right, with soft light shafts."""
    y = np.linspace(0, 1, H)[:, None]; x = np.linspace(0, 1, W)[None, :]
    top = np.array([16, 44, 58]) / 255; deep = np.array([11, 13, 20]) / 255
    t = np.clip(y ** 0.75, 0, 1)
    img = top[None, None, :] * (1 - t[..., None]) + deep[None, None, :] * t[..., None]
    img = np.broadcast_to(img, (H, W, 3)).copy()
    # a glow where the light enters (upper right), falling off with depth
    cx, cy = 0.73, -0.15
    d = np.sqrt(((x - cx) * 1.6) ** 2 + (y - cy) ** 2)
    glow = np.clip(1 - d / 0.95, 0, 1) ** 2.2
    img += glow[..., None] * (np.array([40, 92, 104]) / 255) * 0.85
    # light shafts fanning down from the entry point
    ang = np.arctan2(x - cx, (y - cy) + 1e-6)
    shafts = np.zeros_like(ang)
    for a0, w, s in [(-0.42, 0.030, 0.55), (-0.30, 0.018, 0.45), (-0.17, 0.040, 0.70), (-0.05, 0.022, 0.50),
                     (0.06, 0.034, 0.65), (0.18, 0.016, 0.40), (0.29, 0.028, 0.50)]:
        shafts += s * np.exp(-((ang - a0) / w) ** 2)
    fade = np.clip(1 - (y - 0.0) / 0.95, 0, 1) ** 1.6 * np.clip(1 - np.abs(x - cx) / 0.55, 0, 1)
    img += (shafts * fade)[..., None] * (np.array([120, 200, 205]) / 255) * 0.16
    # left side stays calm for the headline
    calm = np.clip((x - 0.10) / 0.45, 0, 1) ** 1.3
    base = top[None, None, :] * (1 - t[..., None]) + deep[None, None, :] * t[..., None]
    img = base * (1 - calm[..., None] * 0) * (1 - calm[..., None]) + img * calm[..., None]
    return np.clip(img, 0, 1)

def to_surface(img):
    H, W, _ = img.shape
    a = (img * 255).astype(np.uint8)
    buf = np.zeros((H, W, 4), np.uint8); buf[..., 0] = a[..., 2]; buf[..., 1] = a[..., 1]; buf[..., 2] = a[..., 0]; buf[..., 3] = 255
    return cairo.ImageSurface.create_for_data(bytearray(buf.tobytes()), cairo.FORMAT_ARGB32, W, H, W * 4)

def tag(ctx, lx, ly, side, said, result, ok=True, S=1.0):
    """A depth tag hanging off the dive line: what you said, and what happened."""
    fs = 22 * S; pad = 18 * S
    ctx.select_font_face("Geist Mono", 0, 0); ctx.set_font_size(fs)
    w1 = ctx.text_extents(said)[4]; ctx.set_font_size(fs * 0.86); w2 = ctx.text_extents(result)[4]
    w = max(w1, w2) + 2 * pad + 22 * S; h = 92 * S
    x = lx + 64 * S if side > 0 else lx - 64 * S - w; y = ly - h / 2
    # connector
    ctx.move_to(lx, ly); ctx.line_to(x if side > 0 else x + w, ly)
    set_color(ctx, ACCENT, 0.55); ctx.set_line_width(1.5 * S); ctx.stroke()
    ctx.arc(lx, ly, 5 * S, 0, 6.2832); set_color(ctx, ACCENT); ctx.fill()
    # card
    rounded(ctx, x, y, w, h, 12 * S); set_color(ctx, "#0e131c", 0.92); ctx.fill_preserve()
    set_color(ctx, TEXT, 0.10); ctx.set_line_width(1.2 * S); ctx.stroke()
    text(ctx, f"\u201c{said}\u201d", x + pad, y + 38 * S, fs, TEXT, family="Geist Mono")
    dot = ACCENT if ok else "#e6b85c"
    ctx.arc(x + pad + 6 * S, y + 66 * S, 5 * S, 0, 6.2832); set_color(ctx, dot); ctx.fill()
    text(ctx, result, x + pad + 20 * S, y + 72 * S, fs * 0.86, TEXT2, family="Geist Mono")

def chevron(ctx, x, y, size, color):
    ctx.move_to(x, y - size * 0.62); ctx.line_to(x + size * 0.42, y - size * 0.31); ctx.line_to(x, y)
    set_color(ctx, color); ctx.set_line_width(size * 0.13); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()

def check(ctx, x, y, size, color):
    ctx.move_to(x, y - size * 0.32); ctx.line_to(x + size * 0.22, y - size * 0.08); ctx.line_to(x + size * 0.6, y - size * 0.6)
    set_color(ctx, color); ctx.set_line_width(size * 0.12); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()

def terminal(ctx, x, y, w, h, S=1.0):
    rounded(ctx, x, y, w, h + 40 * S, 18 * S); set_color(ctx, CARD); ctx.fill_preserve()
    set_color(ctx, TEXT, 0.09); ctx.set_line_width(1.5 * S); ctx.stroke()
    # title bar: three quiet dots, title in mono
    for i in range(3):
        ctx.arc(x + 30 * S + i * 22 * S, y + 30 * S, 6 * S, 0, 6.2832); set_color(ctx, TEXT, 0.16); ctx.fill()
    text(ctx, "freedive", x + w / 2, y + 37 * S, 20 * S, MUTED, family="Geist Mono", anchor="center")
    ctx.move_to(x, y + 60 * S); ctx.line_to(x + w, y + 60 * S); set_color(ctx, TEXT, 0.07); ctx.set_line_width(1.2 * S); ctx.stroke()
    lines = [
        ("p", "open notepad and type meeting notes"),
        ("ok", "Opening Notepad"), ("ok", "Typed 13 characters"),
        ("p", "play lo-fi beats on youtube"), ("ok", "Opening YouTube results for lo-fi beats"),
        ("p", "chrome kholo"), ("ok", "Opening Chrome"),
    ]
    ly = y + 112 * S; fs = 24 * S
    for kind, s in lines:
        if kind == "p":
            chevron(ctx, x + 38 * S, ly - 2 * S, fs, ACCENT)
            text(ctx, s, x + 70 * S, ly, fs, TEXT, family="Geist Mono")
        else:
            check(ctx, x + 70 * S, ly - 2 * S, fs, ACCENT)
            text(ctx, s, x + 104 * S, ly, fs * 0.92, TEXT2, family="Geist Mono")
        ly += 46 * S

def hero(path, W=2560, H=1280):
    S = W / 1280
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    ctx.set_source_surface(to_surface(water(W, H)), 0, 0); ctx.paint()
    # dive line with depth marks
    lx = int(W * 0.845)
    ctx.move_to(lx, 0); ctx.line_to(lx, H); set_color(ctx, ACCENT, 0.35); ctx.set_line_width(1.6 * S); ctx.stroke()
    for i in range(1, 12):
        yy = i * 56 * S
        if yy > H - 10 * S: break
        ctx.move_to(lx - 6 * S, yy); ctx.line_to(lx + 6 * S, yy); set_color(ctx, ACCENT, 0.28); ctx.set_line_width(1.2 * S); ctx.stroke()
        if i % 2 == 0:
            text(ctx, f"{i * 5} m", lx + 14 * S, yy + 5 * S, 12 * S, MUTED, family="Geist Mono")
    tag(ctx, lx, 132 * S, -1, "open chrome", "opened, offline", True, S)
    tag(ctx, lx, 262 * S, -1, "chrome kholo", "same, in Hinglish", True, S)
    tag(ctx, lx, 392 * S, -1, "shut down", "asks first", False, S)
    # brand
    draw_mark(ctx, 64 * S, 38 * S, 30 * S)
    text(ctx, "freedive", 92 * S, 60 * S, 22 * S, TEXT, weight="Medium")
    # headline on the calm side
    hx = 64 * S
    text(ctx, "Talk to your PC.", hx, 196 * S, 66 * S, TEXT, weight="Medium")
    text(ctx, "No gear needed.", hx, 270 * S, 66 * S, ACCENT, weight="Medium")
    text(ctx, "Free, open source voice control for Windows. Everyday", hx, 326 * S, 20 * S, TEXT2)
    text(ctx, "commands run offline: no API key, no GPU, no subscription.", hx, 354 * S, 20 * S, TEXT2)
    kx = hx; ky = 384 * S
    for k in ["Ctrl", "Alt", "Space"]:
        kx += keycap(ctx, kx, ky, k, S * 1.0) + 8 * S
    text(ctx, "hold to talk", kx + 8 * S, ky + 24 * S, 16 * S, MUTED, family="Geist Mono")
    # product rising from the bottom edge
    terminal(ctx, 64 * S, 462 * S, 720 * S, H - 462 * S, S)
    surf.write_to_png(path)

if __name__ == "__main__":
    hero(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2560, int(sys.argv[3]) if len(sys.argv) > 3 else 1280)


def square(path, N=2160):
    """Square social graphic (LinkedIn, X) in the same world."""
    S = N / 1080
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, N, N); ctx = cairo.Context(surf)
    ctx.set_source_surface(to_surface(water(N, N)), 0, 0); ctx.paint()
    lx = int(N * 0.80)
    ctx.move_to(lx, 0); ctx.line_to(lx, N); set_color(ctx, ACCENT, 0.35); ctx.set_line_width(1.6 * S); ctx.stroke()
    for i in range(1, 20):
        yy = i * 54 * S
        ctx.move_to(lx - 6 * S, yy); ctx.line_to(lx + 6 * S, yy); set_color(ctx, ACCENT, 0.28); ctx.set_line_width(1.2 * S); ctx.stroke()
        if i % 2 == 0:
            text(ctx, f"{i * 5} m", lx + 14 * S, yy + 5 * S, 13 * S, MUTED, family="Geist Mono")
    draw_mark(ctx, 72 * S, 64 * S, 34 * S)
    text(ctx, "freedive", 104 * S, 90 * S, 26 * S, TEXT, weight="Medium")
    hx = 72 * S
    text(ctx, "Talk to your PC.", hx, 262 * S, 78 * S, TEXT, weight="Medium")
    text(ctx, "No gear needed.", hx, 350 * S, 78 * S, ACCENT, weight="Medium")
    text(ctx, "Free, open source voice control for Windows.", hx, 418 * S, 24 * S, TEXT2)
    text(ctx, "Offline by default. Asks before anything risky.", hx, 452 * S, 24 * S, TEXT2)
    kx = hx; ky = 500 * S
    for k in ["Ctrl", "Alt", "Space"]:
        kx += keycap(ctx, kx, ky, k, S * 1.15) + 10 * S
    text(ctx, "hold to talk", kx + 8 * S, ky + 28 * S, 18 * S, MUTED, family="Geist Mono")
    tag(ctx, lx, 660 * S, -1, "open chrome", "opened, offline", True, S * 1.1)
    tag(ctx, lx, 790 * S, -1, "chrome kholo", "same, in Hinglish", True, S * 1.1)
    tag(ctx, lx, 920 * S, -1, "shut down", "asks first", False, S * 1.1)
    text(ctx, "github.com/shen947/freedive", hx, 1020 * S, 20 * S, MUTED, family="Geist Mono")
    surf.write_to_png(path)
