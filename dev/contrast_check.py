"""WCAG contrast check of the design 6.0 colour pairs (light and dark). AA needs 4.5 for text, 3 for large text and icons."""
import io, os, re
CSS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "HealthPortfolio", "static", "css", "style.css")
s = io.open(CSS, encoding="utf-8").read()
light_block = s[s.index(":root {"):s.index("}", s.index(":root {"))]
dark_start = s.index(":root {", s.index("prefers-color-scheme: dark"))
dark_block = s[dark_start:s.index("}", dark_start)]
def toks(block):
    return {k: v for k, v in re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", block)}
L = toks(light_block); D = dict(L); D.update(toks(dark_block))
def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + .05) / (lb + .05)
PAIRS = [("text", "bg", 4.5), ("text", "surface", 4.5), ("muted", "surface", 4.5), ("muted", "bg", 4.5), ("muted", "surface-2", 4.5),
         ("primary", "surface", 4.5), ("primary", "bg", 4.5), ("on-primary", "primary", 4.5), ("primary", "primary-soft", 4.5),
         ("ok", "ok-bg", 4.5), ("low", "low-bg", 4.5), ("high", "high-bg", 4.5), ("none", "none-bg", 4.5), ("info", "info-bg", 4.5),
         ("high", "surface", 4.5), ("low", "surface", 4.5), ("ok", "surface", 4.5), ("focus", "surface", 3), ("focus", "bg", 3)]
bad = 0
for name, T in (("light", L), ("dark", D)):
    for fg, bg, need in PAIRS:
        r = ratio(T[fg], T[bg])
        flag = "" if r >= need else "   <-- below " + str(need)
        bad += r < need
        print(f"{name:5} {fg:>10} on {bg:<12} {r:5.2f}{flag}")
# staff bar text
for fg in ("#f2f5f8",):
    print(f"staff  bar text on #0b1f33 {ratio(fg, '#0b1f33'):5.2f}")
print("pairs below AA:", bad)
