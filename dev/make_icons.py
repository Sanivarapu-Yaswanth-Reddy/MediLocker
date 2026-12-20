"""Draws the app icons (PNG) used when the app is installed on a phone or computer.

    python dev/make_icons.py        writes HealthPortfolio/static/icons/*.png

The design is the favicon (static/favicon.svg): a white pulse line on a teal rounded square.
No libraries: each pixel's coverage is worked out from its distance to the shapes (anti-aliased),
and the PNG file is written with zlib.
"""
import math, os, struct, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "HealthPortfolio", "static", "icons")
TEAL, WHITE = (11, 122, 111), (255, 255, 255)   # #0b7a6f, the design 6.0 tint
# the favicon's path on its 32 x 32 grid: M5 17h5l2.5-6 4 11 3-8 1.5 3H27, stroke 2.6
PULSE = [(5, 17), (10, 17), (12.5, 11), (16.5, 22), (19.5, 14), (21, 17), (27, 17)]
STROKE, RADIUS = 2.6, 8


def seg_dist(px, py, a, b):
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def rounded_rect_sd(px, py, size, r):
    """Signed distance to a rounded square from 0 to size (negative inside)."""
    qx, qy = abs(px - size / 2) - (size / 2 - r), abs(py - size / 2) - (size / 2 - r)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r


def draw(size, maskable=False):
    """RGBA rows. maskable: full-bleed background with the line inside the middle 80% (the safe zone)."""
    scale = size / 32 * (0.72 if maskable else 1)
    offset = size / 2 - 16 * scale
    pts = [(x * scale + offset, y * scale + offset) for x, y in PULSE]
    half = STROKE * scale / 2
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            cx, cy = x + 0.5, y + 0.5
            bg = 1.0 if maskable else max(0.0, min(1.0, 0.5 - rounded_rect_sd(cx, cy, size, RADIUS * size / 32)))
            d = min(seg_dist(cx, cy, pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            line = max(0.0, min(1.0, half - d + 0.5)) * bg
            rgb = [round(TEAL[k] * (1 - line) + WHITE[k] * line) for k in range(3)]
            row += bytes(rgb + [round(255 * bg)])
        rows.append(bytes(row))
    return rows


def png(rows, size):
    raw = b"".join(b"\x00" + r for r in rows)
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, size, maskable in (("icon-192.png", 192, False), ("icon-512.png", 512, False),
                                 ("icon-512-maskable.png", 512, True), ("apple-touch-icon.png", 180, True)):
        open(os.path.join(OUT, name), "wb").write(png(draw(size, maskable), size))
        print("wrote", name)
