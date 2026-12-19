import sys; sys.path.insert(0, __import__("os").path.dirname(__file__))
import cairocffi as cairo
from brand import *


def png_mark(path, size, with_bg=True):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size); ctx = cairo.Context(surf)
    if with_bg:
        rounded(ctx, 0, 0, size, size, size * 0.22); set_color(ctx, BG); ctx.fill()
    draw_mark(ctx, size * 0.2, size * 0.16, size * 0.68)
    surf.write_to_png(path)

def svg_mark(path, size=128):
    surf = cairo.SVGSurface(path, size, size); ctx = cairo.Context(surf)
    rounded(ctx, 0, 0, size, size, size * 0.22); set_color(ctx, BG); ctx.fill()
    draw_mark(ctx, size * 0.2, size * 0.16, size * 0.68)
    surf.finish()

def wordmark(path, h=96):
    w = int(h * 4.2)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); ctx = cairo.Context(surf)
    draw_mark(ctx, 0, h * 0.1, h * 0.8)
    text(ctx, "freedive", h * 0.78, h * 0.68, h * 0.56, TEXT, weight="Medium")
    surf.write_to_png(path)

out = sys.argv[1]
svg_mark(f"{out}/logo.svg"); png_mark(f"{out}/logo-512.png", 512); wordmark(f"{out}/wordmark.png", 120)
