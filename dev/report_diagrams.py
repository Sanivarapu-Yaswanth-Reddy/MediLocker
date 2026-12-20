"""Draws the flowchart, data flow diagram and ER diagram for the investigatory project report.

    python dev/report_diagrams.py <output folder>
"""
import math
import os
import sys

import pymupdf

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

TEAL = (0.05, 0.45, 0.42)
TEAL_BG = (0.89, 0.96, 0.95)
GREY_BG = (0.95, 0.95, 0.96)
BLUE = (0.0, 0.36, 0.72)
BLUE_BG = (0.90, 0.94, 1.0)
AMBER_BG = (1.0, 0.96, 0.86)
AMBER = (0.72, 0.47, 0.0)
INK = (0.12, 0.12, 0.14)
FONT = "helv"
BOLD = "hebo"


def centre_text(page, rect, text, size=10, bold=False, color=INK):
    lines = text.split("\n")
    lh = size * 1.25
    y = rect.y0 + (rect.height - lh * len(lines)) / 2 + size * 0.95
    for line in lines:
        f = BOLD if bold else FONT
        w = pymupdf.get_text_length(line, fontname=f, fontsize=size)
        page.insert_text((rect.x0 + (rect.width - w) / 2, y), line, fontname=f, fontsize=size, color=color)
        y += lh


def box(page, rect, text, fill=TEAL_BG, stroke=TEAL, size=10, bold=False, radius=0.18):
    rect = pymupdf.Rect(rect)
    page.draw_rect(rect, color=stroke, fill=fill, width=1.2, radius=radius)
    centre_text(page, rect, text, size, bold)
    return rect


def oval(page, rect, text, fill=TEAL, size=10):
    rect = pymupdf.Rect(rect)
    page.draw_rect(rect, color=fill, fill=fill, width=1, radius=0.5)
    centre_text(page, rect, text, size, True, (1, 1, 1))
    return rect


def diamond(page, rect, text, size=9.5):
    rect = pymupdf.Rect(rect)
    cx, cy = (rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2
    pts = [(cx, rect.y0), (rect.x1, cy), (cx, rect.y1), (rect.x0, cy), (cx, rect.y0)]
    page.draw_polyline(pts, color=AMBER, fill=AMBER_BG, width=1.2)
    centre_text(page, rect, text, size, True)
    return rect


def arrow(page, a, b, label=None, color=INK, size=8, label_offset=(4, -3)):
    page.draw_line(a, b, color=color, width=1.1)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    L, w = 7, 3.5
    p1 = (b[0] - L * math.cos(ang) + w * math.sin(ang), b[1] - L * math.sin(ang) - w * math.cos(ang))
    p2 = (b[0] - L * math.cos(ang) - w * math.sin(ang), b[1] - L * math.sin(ang) + w * math.cos(ang))
    page.draw_polyline([b, p1, p2, b], color=color, fill=color, width=0.5)
    if label:
        mx, my = (a[0] + b[0]) / 2 + label_offset[0], (a[1] + b[1]) / 2 + label_offset[1]
        page.insert_text((mx, my), label, fontname=FONT, fontsize=size, color=(0.3, 0.3, 0.35))


def polyarrow(page, pts, label=None):
    for i in range(len(pts) - 2):
        page.draw_line(pts[i], pts[i + 1], color=INK, width=1.1)
    arrow(page, pts[-2], pts[-1], label)


def save(doc, name):
    doc[0].get_pixmap(dpi=220).save(os.path.join(OUT, name))


# ---------------------------------------------------------------- flowchart
doc = pymupdf.open()
W, H = 520, 640
pg = doc.new_page(width=W, height=H)
cx = W / 2
start = oval(pg, (cx - 55, 15, cx + 55, 45), "START")
openapp = box(pg, (cx - 95, 70, cx + 95, 102), "Open MediLocker in a browser or phone")
d1 = diamond(pg, (cx - 85, 125, cx + 85, 185), "Has an\naccount?")
reg = box(pg, (W - 150, 135, W - 15, 175), "Register (18+)\nget recovery code", size=9)
login = box(pg, (cx - 110, 210, cx + 110, 245), "Log in (password + optional 2-step code)")
today = box(pg, (cx - 130, 270, cx + 130, 305), "TODAY dashboard: ring, alerts, due check-ups", bold=True, fill=BLUE_BG, stroke=BLUE)
arrow(pg, (cx, 45), (cx, 70))
arrow(pg, (cx, 102), (cx, 125))
arrow(pg, (cx, 185), (cx, 210), "Yes", label_offset=(5, 2))
arrow(pg, (cx + 85, 155), (W - 150, 155), "No", label_offset=(-8, -4))
polyarrow(pg, [(W - 82, 175), (W - 82, 227), (cx + 110, 227)])
arrow(pg, (cx, 245), (cx, 270))

opts = ["Add lab report\n/ one result", "Read report\n(PDF / FHIR)", "Lifestyle\nlog", "My record\n& documents",
        "MediLocker\n& sharing"]
bw, gap = 84, 8
x0 = (W - (5 * bw + 4 * gap)) / 2
pg.draw_line((x0 + bw / 2, 325), (x0 + 4 * (bw + gap) + bw / 2, 325), color=INK, width=1.1)
pg.draw_line((cx, 305), (cx, 325), color=INK, width=1.1)
for i, t in enumerate(opts):
    x = x0 + i * (bw + gap)
    arrow(pg, (x + bw / 2, 325), (x + bw / 2, 342))
    box(pg, (x, 342, x + bw, 382), t, size=8.5, fill=GREY_BG, stroke=(0.5, 0.5, 0.55))
    pg.draw_line((x + bw / 2, 382), (x + bw / 2, 400), color=INK, width=1.1)
pg.draw_line((x0 + bw / 2, 400), (x0 + 4 * (bw + gap) + bw / 2, 400), color=INK, width=1.1)
arrow(pg, (cx, 400), (cx, 418))
check = box(pg, (cx - 125, 418, cx + 125, 458), "Validate input (browser + server), then\nsave to MySQL in one transaction", size=9.5)
status = box(pg, (cx - 125, 482, cx + 125, 522), "Work out LOW / NORMAL / HIGH by age and\ngender; open or close alerts", size=9.5)
arrow(pg, (cx, 458), (cx, 482))
d2 = diamond(pg, (cx - 75, 545, cx + 75, 595), "More\nto do?")
arrow(pg, (cx, 522), (cx, 545))
polyarrow(pg, [(cx - 75, 570), (14, 570), (14, 287), (cx - 130, 287)], None)
pg.insert_text((24, 565), "Yes", fontname=FONT, fontsize=8, color=(0.3, 0.3, 0.35))
end = oval(pg, (W - 125, 555, W - 30, 585), "LOG OUT / END", size=9)
arrow(pg, (cx + 75, 570), (W - 125, 570), "No", label_offset=(-8, -4))
save(doc, "flowchart.png")

# ---------------------------------------------------------------- data flow diagram (level 1)
doc = pymupdf.open()
W, H = 560, 440
pg = doc.new_page(width=W, height=H)


def entity(rect, text):
    return box(pg, rect, text, fill=BLUE_BG, stroke=BLUE, bold=True, radius=None)


def process(rect, text):
    return box(pg, rect, text, fill=TEAL_BG, stroke=TEAL, size=9, radius=0.35)


def store(y, text, x0=395, x1=545):
    pg.draw_line((x0, y), (x1, y), color=INK, width=1)
    pg.draw_line((x0, y + 26), (x1, y + 26), color=INK, width=1)
    pg.draw_line((x0 + 28, y), (x0 + 28, y + 26), color=INK, width=1)
    pg.insert_text((x0 + 6, y + 17), text.split(" ", 1)[0], fontname=BOLD, fontsize=8.5, color=INK)
    pg.insert_text((x0 + 34, y + 17), text.split(" ", 1)[1], fontname=FONT, fontsize=8.5, color=INK)
    return y + 13


patient = entity((15, 30, 100, 340), "PATIENT")
hosp = entity((15, 380, 120, 425), "HOSPITAL\nSTAFF")
doctor = entity((395, 380, 545, 425), "DOCTOR /\nCARER")
ys = [30, 95, 160, 225, 290]
names = ["1.0  Manage account\n(register, log in, 2-step)", "2.0  Record health data\n(results, PDFs, lifestyle)",
         "3.0  Check ranges\n& raise alerts", "4.0  Consent & access\n(approve, scope, log)",
         "5.0  Share with a doctor\n(link + optional PIN)"]
stores = ["D1 Users", "D2 Health records", "D3 Ranges & alerts", "D4 Access requests & log", "D5 Share links"]
flows = [("login details", 1), ("lab values, PDFs", 1), ("alerts, advice", -1), ("approve / refuse", 1), ("create link", 1)]
procs = []
for y, n, st, (lab, d) in zip(ys, names, stores, flows):
    p = process((175, y, 345, y + 40), n)
    procs.append(p)
    s = store(y + 7, st)
    arrow(pg, (p.x1, s - 4), (395, s - 4))
    arrow(pg, (395, s + 4), (p.x1, s + 4))
    a, b = ((100, y + 20), (175, y + 20)) if d == 1 else ((175, y + 20), (100, y + 20))
    arrow(pg, a, b)
    pg.insert_text((106, y + 15), lab, fontname=FONT, fontsize=7.5, color=(0.3, 0.3, 0.35))
p4 = procs[3]
polyarrow(pg, [(120, 395), (150, 395), (150, 252), (175, 252)])
pg.insert_text((124, 390), "request", fontname=FONT, fontsize=7.5, color=(0.3, 0.3, 0.35))
polyarrow(pg, [(175, 238), (140, 238), (140, 410), (120, 410)])
pg.insert_text((124, 421), "approved view", fontname=FONT, fontsize=7.5, color=(0.3, 0.3, 0.35))
polyarrow(pg, [(260, 330), (260, 402), (395, 402)])
pg.insert_text((268, 396), "read-only view (no private items)", fontname=FONT, fontsize=7.5, color=(0.3, 0.3, 0.35))
save(doc, "dfd.png")

# ---------------------------------------------------------------- ER diagram
doc = pymupdf.open()
W, H = 580, 470
pg = doc.new_page(width=W, height=H)


def table(x, y, name, cols, w=150):
    hh, rh = 20, 13
    h = hh + rh * len(cols) + 6
    r = pymupdf.Rect(x, y, x + w, y + h)
    pg.draw_rect(r, color=TEAL, fill=(1, 1, 1), width=1.2)
    pg.draw_rect(pymupdf.Rect(x, y, x + w, y + hh), color=TEAL, fill=TEAL, width=1.2)
    centre_text(pg, pymupdf.Rect(x, y, x + w, y + hh), name, 9.5, True, (1, 1, 1))
    for i, c in enumerate(cols):
        key = c.startswith("*") or c.startswith("#")
        txt = c.lstrip("*#")
        tag = "PK " if c.startswith("*") else ("FK " if c.startswith("#") else "   ")
        yy = y + hh + 11 + i * rh
        pg.insert_text((x + 6, yy), tag, fontname=BOLD, fontsize=7, color=AMBER if key else INK)
        pg.insert_text((x + 24, yy), txt, fontname=BOLD if c.startswith("*") else FONT, fontsize=8, color=INK)
    return r


users = table(215, 15, "USERS", ["*user_id", "username", "password_hash", "name", "date_of_birth", "gender", "locker_id"])
records = table(15, 170, "HEALTH_RECORDS", ["*record_id", "#user_id", "#test_id", "value", "test_date"])
tests = table(15, 330, "TEST_TYPES", ["*test_id", "#category_id", "test_name", "unit"])
ranges = table(215, 330, "REFERENCE_RANGES", ["*range_id", "#test_id", "minimum_value", "maximum_value", "applicable_gender"])
alerts = table(215, 175, "HEALTH_ALERTS", ["*alert_id", "#user_id", "#record_id", "status", "is_resolved"])
hosp = table(415, 15, "HOSPITALS", ["*hospital_id", "hospital_code", "name", "city"], w=150)
req = table(415, 155, "ACCESS_REQUESTS", ["*request_id", "#patient_id", "#hospital_id", "#staff_id", "scopes, hours", "status"], w=150)
log = table(415, 330, "ACCESS_LOG", ["*log_id", "#request_id", "#staff_id", "section", "at"], w=150)


def rel(a, b, la, lb, mid=None):
    pts = [a] + (mid or []) + [b]
    for i in range(len(pts) - 1):
        pg.draw_line(pts[i], pts[i + 1], color=INK, width=1)
    for end, nxt, lab in ((pts[0], pts[1], la), (pts[-1], pts[-2], lb)):
        dx, dy = nxt[0] - end[0], nxt[1] - end[1]
        n = math.hypot(dx, dy) or 1
        x, y = end[0] + dx / n * 9, end[1] + dy / n * 9
        if abs(dx) > abs(dy):
            pg.insert_text((x - 3, y - 4), lab, fontname=BOLD, fontsize=8.5, color=AMBER)
        else:
            pg.insert_text((x + 4, y + 4), lab, fontname=BOLD, fontsize=8.5, color=AMBER)


rel((215, 60), (90, 170), "1", "N", [(90, 60)])                      # users - records
rel((90, 330), (90, 256), "1", "N")                                   # tests - records
rel((215, 380), (165, 380), "N", "1")                                 # ranges - tests
rel((290, 128), (290, 175), "1", "N")                                 # users - alerts
rel((165, 220), (215, 220), "1", "1")                                 # records - alerts
rel((365, 90), (415, 200), "1", "N", [(390, 90), (390, 200)])         # users - requests
rel((490, 98), (490, 155), "1", "N")                                  # hospitals - requests
rel((490, 255), (490, 330), "1", "N")                                 # requests - log
pg.insert_text((15, 455), "PK = primary key    FK = foreign key    1 / N = one-to-many relationship   "
               "(8 of the 32 tables shown)", fontname=FONT, fontsize=8, color=(0.35, 0.35, 0.4))
save(doc, "er.png")
print("done")

# ---------------------------------------------------------------- hub: MediLocker as one centralised unit
doc = pymupdf.open()
W, H = 560, 450
pg = doc.new_page(width=W, height=H)
cx, cy = W / 2, H / 2
spokes = [
    ("THE PERSON", "results, lifestyle,\nmedicines, check-ups", BLUE_BG, BLUE),
    ("FAMILY & GUARDIANS", "children's lockers,\nanswer for elders", BLUE_BG, BLUE),
    ("DOCTORS", "share link or approved\naccess; signed visit notes", TEAL_BG, TEAL),
    ("HOSPITAL DESK", "find by MediLocker number,\nrequest access in seconds", TEAL_BG, TEAL),
    ("EMERGENCY", "blood group, allergies,\nmedicines (break-glass)", AMBER_BG, AMBER),
    ("LABS", "PDF reports read\nautomatically", GREY_BG, (0.5, 0.5, 0.55)),
    ("DOCUMENTS", "prescriptions, discharge\nsummaries, scans", GREY_BG, (0.5, 0.5, 0.55)),
    ("NATIONAL SYSTEMS", "FHIR export, LOINC codes,\nABHA number (ABDM)", GREY_BG, (0.5, 0.5, 0.55)),
]
R = 190
bw, bh = 148, 50
for i, (title, sub, fill, stroke) in enumerate(spokes):
    ang = -math.pi / 2 + i * 2 * math.pi / len(spokes)
    x, y = cx + R * 1.03 * math.cos(ang), cy + R * math.sin(ang)
    rect = pymupdf.Rect(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2)
    # line from the hub edge to the box
    hx, hy = cx + 62 * math.cos(ang), cy + 62 * math.sin(ang)
    ex, ey = x - (bh / 2 + 2) * math.cos(ang) * 2.9, y - (bh / 2 + 2) * math.sin(ang)
    page_line = pg.draw_line((hx, hy), (ex, ey), color=(0.55, 0.6, 0.62), width=1.4, dashes="[3 2] 0")
    pg.draw_rect(rect, color=stroke, fill=fill, width=1.2, radius=0.2)
    centre_text(pg, pymupdf.Rect(rect.x0, rect.y0 + 3, rect.x1, rect.y0 + 17), title, 8.5, True)
    centre_text(pg, pymupdf.Rect(rect.x0, rect.y0 + 16, rect.x1, rect.y1 - 2), sub, 7.5)
pg.draw_circle((cx, cy), 62, color=TEAL, fill=TEAL, width=1)
pg.draw_circle((cx, cy), 68, color=TEAL, width=1.2)
centre_text(pg, pymupdf.Rect(cx - 60, cy - 30, cx + 60, cy + 30), "MEDILOCKER\none record,\nthe patient's consent", 9.5, True, (1, 1, 1))
save(doc, "hub.png")
print("hub done")

# ---------------------------------------------------------------- empathy map (4 W's) for a typical user
doc = pymupdf.open()
W, H = 560, 330
pg = doc.new_page(width=W, height=H)
cx, cy = W / 2, H / 2
quads = [
    ((15, 15, cx - 5, cy - 5), "SAYS", BLUE_BG, BLUE,
     ['"My reports are somewhere at home."', '"I don\'t remember my BP tablet\'s name."',
      '"Do I really need this test again?"']),
    ((cx + 5, 15, W - 15, cy - 5), "THINKS", TEAL_BG, TEAL,
     ["Is this number bad for my age?", "Who else will see my medical data?",
      "What if my parent falls ill while I'm away?"]),
    ((15, cy + 5, cx - 5, H - 15), "DOES", GREY_BG, (0.42, 0.42, 0.47),
     ["Keeps reports in folders and phone photos.", "Repeats the same history at every hospital.",
      "Searches the internet to understand results."]),
    ((cx + 5, cy + 5, W - 15, H - 15), "FEELS", AMBER_BG, AMBER,
     ["Before: worried, confused, tired of repeat", "tests and paperwork.",
      "After: in control: one record, shared only", "with consent."]),
]
for rect, title, fill, stroke, lines in quads:
    r = pymupdf.Rect(rect)
    pg.draw_rect(r, color=stroke, fill=fill, width=1.3, radius=0.06)
    top = r.y0 < cy
    left = r.x0 < cx
    pad = 16 if left else 22
    ty = r.y0 + 26 if top else r.y0 + 62
    pg.insert_text((r.x0 + pad, ty), title, fontname=BOLD, fontsize=12.5, color=stroke)
    ty += 20
    for ln in lines:
        pg.insert_text((r.x0 + pad, ty), ln, fontname=FONT, fontsize=9.2, color=INK)
        ty += 13.5
pg.draw_circle((cx, cy), 50, color=TEAL, fill=(1, 1, 1), width=2)
centre_text(pg, pymupdf.Rect(cx - 48, cy - 30, cx + 48, cy + 30),
            "TYPICAL USER\nadult with high BP,\ncares for an\nelderly parent", 8, True)
save(doc, "empathy.png")

# ---------------------------------------------------------------- smart features: how a lab report becomes advice
doc = pymupdf.open()
W, H = 560, 300
pg = doc.new_page(width=W, height=H)
steps = [
    ("LAB REPORT\nPDF", BLUE_BG, BLUE),
    ("1. Read the text\n(pypdf)", TEAL_BG, TEAL),
    ("2. Recognise tests,\nvalues, units, date", TEAL_BG, TEAL),
    ("3. Convert units,\ncheck plausibility", TEAL_BG, TEAL),
    ("4. Person checks\nand saves", AMBER_BG, AMBER),
]
bw, bh, gapx = 96, 46, 12
x = 15
y = 30
for i, (t, fill, stroke) in enumerate(steps):
    box(pg, (x, y, x + bw, y + bh), t, fill=fill, stroke=stroke, size=8.5, bold=(i == 0))
    if i < len(steps) - 1:
        arrow(pg, (x + bw, y + bh / 2), (x + bw + gapx, y + bh / 2))
    x += bw + gapx
# down to the rules engine
last_cx = x - gapx - bw / 2
polyarrow(pg, [(last_cx, y + bh), (last_cx, 112), (W / 2 + 120, 112)])
eng = box(pg, (W / 2 - 120, 98, W / 2 + 120, 140),
          "5. Rules engine: compare with the range for the\nperson's age and gender on the test date",
          fill=TEAL, stroke=TEAL, size=8.8, bold=True)
centre_text(pg, eng, "5. Rules engine: compare with the range for the\nperson's age and gender on the test date",
            8.8, True, (1, 1, 1))
outs = [("LOW / NORMAL / HIGH\n+ borderline band", BLUE_BG, BLUE),
        ("Alerts open\nor close", AMBER_BG, AMBER),
        ("Food and lifestyle\nguidance", TEAL_BG, TEAL),
        ("Check-up plan and\nheart risk score", TEAL_BG, TEAL),
        ("Trend chart with\nmedicine changes", GREY_BG, (0.5, 0.5, 0.55))]
ow = 100
ox = (W - (5 * ow + 4 * 8)) / 2
pg.draw_line((W / 2, 140), (W / 2, 168), color=INK, width=1.1)
pg.draw_line((ox + ow / 2, 168), (ox + 4 * (ow + 8) + ow / 2, 168), color=INK, width=1.1)
for i, (t, fill, stroke) in enumerate(outs):
    xx = ox + i * (ow + 8)
    arrow(pg, (xx + ow / 2, 168), (xx + ow / 2, 188))
    box(pg, (xx, 188, xx + ow, 232), t, fill=fill, stroke=stroke, size=8.3)
pg.insert_text((15, 268), "Every rule is written in Python (logic.py, report_reader.py) and covered by unit tests, "
               "so the app can always explain why it shows a result.", fontname=FONT, fontsize=8, color=(0.35, 0.35, 0.4))
save(doc, "smart.png")
print("extra done")
