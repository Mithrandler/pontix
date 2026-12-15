"""Desenează sigla Pontix (ceas cu bifă) cu Pillow; folosită de tray și de tools/make_logo.py."""
from __future__ import annotations

from PIL import Image, ImageDraw

BG = "#1b1d22"
BLUE = "#4c8dff"
WHITE = "#ffffff"


def draw_logo(size: int = 1024, ring: str = BLUE, check: str = WHITE, bg: str | None = BG,
              hands: str = BLUE) -> Image.Image:
    """Desenează logo-ul la `size` px (în coordonate 0..100, supraeșantionat 1:1 la `size`)."""
    s = size / 100.0
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if bg:
        d.rounded_rectangle((0, 0, size - 1, size - 1), radius=22 * s, fill=bg)
    cx = cy = 50 * s
    r = 33 * s
    w = 8 * s
    d.ellipse((cx - r - w / 2, cy - r - w / 2, cx + r + w / 2, cy + r + w / 2), outline=ring, width=round(w))
    # ace: ora 12 și ora ~3 (scurte, groase)
    def line(p, q, col, width):
        d.line([(p[0] * s, p[1] * s), (q[0] * s, q[1] * s)], fill=col, width=round(width * s))
        for x, y in (p, q):
            rr = width * s / 2
            d.ellipse((x * s - rr, y * s - rr, x * s + rr, y * s + rr), fill=col)
    line((50, 50), (50, 29), hands, 6)
    line((50, 50), (37, 50), hands, 6)
    # bifa, jos-dreapta, cu margine de culoarea fundalului ca să se separe de cadran
    pts = [(54, 66), (64, 76), (84, 52)]
    if bg:
        line(pts[0], pts[1], bg, 17)
        line(pts[1], pts[2], bg, 17)
    line(pts[0], pts[1], check, 10)
    line(pts[1], pts[2], check, 10)
    return img
