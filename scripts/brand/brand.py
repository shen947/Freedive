"""Freedive brand: palette, mark, and drawing helpers (cairo)."""
import cairocffi as cairo

# Ink ramp (dark) + one accent
BG = "#0b0d14"; DEEP = "#07080d"; CARD = "#11141c"; RAISED = "#1a1e28"
TEXT = "#eef0f5"; TEXT2 = "#a3a9b8"; MUTED = "#7a8296"
ACCENT = "#8fe3d2"          # sea-glass
ACCENT_INK = "#0b2a26"       # dark text on accent

def rgb(h, a=1.0):
    h = h.lstrip("#"); return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)

def set_color(ctx, h, a=1.0):
    ctx.set_source_rgba(*rgb(h, a))

# Pointer in a 24x26 unit box, tip at (0,0)
POINTER = [(0, 0), (0, 21), (5.2, 16.2), (9.2, 25), (12.8, 23.4), (8.9, 14.8), (16, 14.8)]

def draw_mark(ctx, x, y, size, color=ACCENT):
    """Pointer with two bubbles rising from its tip. size = total height in px."""
    s = size / 34.0
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    ctx.translate(4, 9)  # room for bubbles above the tip
    ctx.move_to(*POINTER[0])
    for p in POINTER[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    set_color(ctx, color); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_width(1.6)
    ctx.fill_preserve(); ctx.stroke()
    # bubbles: rings, rising up and to the right
    ctx.set_line_width(1.9)
    ctx.arc(9.5, -3.2, 2.6, 0, 6.2832); ctx.stroke()
    ctx.arc(15.6, -7.6, 1.7, 0, 6.2832); ctx.stroke()
    ctx.restore()

def text(ctx, s, x, y, size, color=TEXT, weight="Regular", family="Geist", anchor="left", tracking=0.0):
    face = {"Regular": cairo.FONT_WEIGHT_NORMAL}
    ctx.select_font_face(f"{family} {weight}" if weight != "Regular" else family,
                         cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    w = ctx.text_extents(s)[4] + tracking * size * max(len(s) - 1, 0)
    if anchor == "center": x -= w / 2
    elif anchor == "right": x -= w
    set_color(ctx, color)
    if tracking:
        cx = x
        for ch in s:
            ctx.move_to(cx, y); ctx.show_text(ch); cx += ctx.text_extents(ch)[4] + tracking * size
    else:
        ctx.move_to(x, y); ctx.show_text(s)
    return w

def rounded(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -1.5708, 0); ctx.arc(x + w - r, y + h - r, r, 0, 1.5708)
    ctx.arc(x + r, y + h - r, r, 1.5708, 3.1416); ctx.arc(x + r, y + r, r, 3.1416, 4.7124)
    ctx.close_path()

def keycap(ctx, x, y, label, size=1.0, family="Geist Mono"):
    """A physical-looking keycap. Returns width."""
    h = 36 * size; pad = 12 * size; fs = 14 * size
    ctx.select_font_face(family, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); ctx.set_font_size(fs)
    w = max(ctx.text_extents(label)[4] + 2 * pad, h)
    # base (darker, gives depth)
    rounded(ctx, x, y + 3 * size, w, h, 8 * size); set_color(ctx, DEEP); ctx.fill()
    # top
    rounded(ctx, x, y, w, h, 8 * size); set_color(ctx, RAISED); ctx.fill_preserve()
    set_color(ctx, TEXT, 0.10); ctx.set_line_width(1 * size); ctx.stroke()
    # top highlight
    ctx.move_to(x + 8 * size, y + 1.2 * size); ctx.line_to(x + w - 8 * size, y + 1.2 * size)
    set_color(ctx, "#ffffff", 0.10); ctx.stroke()
    text(ctx, label, x + w / 2, y + h / 2 + fs * 0.36, fs, TEXT, family=family, anchor="center")
    return w
