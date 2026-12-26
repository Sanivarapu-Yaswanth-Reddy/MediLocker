"""Builds the CBSE computer science investigatory project report on Health Portfolio (Word file).

Follows the layout of a typical school investigatory project: title page, certificate,
acknowledgement, index, the chapters, and the complete source code (dev/code_listing.py) at the end.

    python dev/build_project_report.py <screenshots folder> <diagrams folder> <output .docx> [roll number]

With a roll number the cover, certificate and acknowledgement are that student's own; without one they are joint.

Then dev/finish_project_report.ps1 opens it in Word, fills in the index and saves the PDF.
"""
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SHOTS, DIAG, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
HERE = os.path.dirname(os.path.abspath(__file__))
ICON = os.path.join(HERE, "report_assets", "dps_logo.png")   # school logo, taken from the sample report

RED = RGBColor(0xC0, 0x00, 0x00)
BLUE = RGBColor(0x1F, 0x6F, 0xC1)
GREEN = RGBColor(0x0B, 0x73, 0x6B)
INK = RGBColor(0x1E, 0x1E, 0x22)
GREY = RGBColor(0x59, 0x59, 0x60)
FONT = "Arial"
YEAR = "2026-27"
TITLE = "HEALTH PORTFOLIO: A PERSONAL HEALTH RECORD FOR FAMILIES AND DOCTORS"
STUDENTS = [("S. Yaswanth Reddy", "27"), ("V. Chandrahas Varma", "32")]
OWNER = next((x for x in STUDENTS if x[1] == sys.argv[4]), None) if len(sys.argv) > 4 else None
assert len(sys.argv) < 5 or OWNER, "no student has that roll number"
SHOWN = [OWNER] if OWNER else STUDENTS                       # whose copy this is
PARTNER = next((x for x in STUDENTS if x != OWNER), None)
TEACHER, PRINCIPAL = "Shiva Prasad", "Nandita Sunkara"
CLASS_SECTION = "XII - B"
GITHUB = "https://github.com/Sanivarapu-Yaswanth-Reddy/HealthPortfolioApp_"

doc = Document()

# ------------------------------------------------------------------ page set-up
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
sec.top_margin = sec.bottom_margin = Cm(2.3)
sec.left_margin = sec.right_margin = Cm(2.3)
sec.footer_distance = Cm(1.2)


def page_border(section):
    sp = section._sectPr
    b = OxmlElement("w:pgBorders")
    b.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "12")
        e.set(qn("w:space"), "24")
        e.set(qn("w:color"), "000000")
        b.append(e)
    sp.append(b)


def add_field(run, code):
    for kind, text in (("begin", None), (None, code), ("separate", None), (None, "1"), ("end", None)):
        if kind:
            f = OxmlElement("w:fldChar")
            f.set(qn("w:fldCharType"), kind)
            run._r.append(f)
        elif text == code:
            t = OxmlElement("w:instrText")
            t.set(qn("xml:space"), "preserve")
            t.text = code
            run._r.append(t)
        else:
            t = OxmlElement("w:t")
            t.text = text
            run._r.append(t)


page_border(sec)
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = fp.add_run()
r.font.name, r.font.size = FONT, Pt(10)
add_field(r, "PAGE")

# ------------------------------------------------------------------ styles
st = doc.styles["Normal"]
st.font.name, st.font.size, st.font.color.rgb = FONT, Pt(11), INK
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.2

for name, size, color in (("Heading 1", 20, RED), ("Heading 2", 13, BLUE), ("Heading 3", 11.5, BLUE)):
    h = doc.styles[name]
    h.font.name, h.font.size, h.font.bold, h.font.color.rgb = FONT, Pt(size), True, color
    h.font.italic = False
    rpr = h.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if fonts.get(qn(a)) is not None:
            del fonts.attrib[qn(a)]
    h.paragraph_format.space_before = Pt(14 if name != "Heading 1" else 0)
    h.paragraph_format.space_after = Pt(8 if name == "Heading 1" else 4)
    h.paragraph_format.keep_with_next = True
doc.styles["Heading 1"].paragraph_format.page_break_before = True
for lvl in ("TOC 1", "TOC 2"):
    try:
        s = doc.styles[lvl]
    except KeyError:
        from docx.enum.style import WD_STYLE_TYPE
        s = doc.styles.add_style(lvl, WD_STYLE_TYPE.PARAGRAPH)
    s.font.name, s.font.size = FONT, Pt(10.5 if lvl == "TOC 1" else 10)
    s.font.bold = lvl == "TOC 1"
    s.paragraph_format.space_after = Pt(1.5 if lvl == "TOC 1" else 0)
    s.paragraph_format.line_spacing = 1.0
    s.paragraph_format.left_indent = Cm(0 if lvl == "TOC 1" else 0.6)


# ------------------------------------------------------------------ helpers
def runs(p, text, size=None, color=None, italic=False):
    """Add text with **bold** spans."""
    for i, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        r = p.add_run(part)
        r.bold = i % 2 == 1
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = color
    return p


def P(text, align="justify", **kw):
    p = doc.add_paragraph()
    p.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    return runs(p, text, **kw)


def H1(text):
    return doc.add_heading(text, level=1)


def H2(text):
    return doc.add_heading(text, level=2)


def H3(text):
    return doc.add_heading(text, level=3)


def bullets(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        p.paragraph_format.space_after = Pt(3)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        runs(p, it.replace("**", ""))


def numbered(items):
    for i, it in enumerate(items, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.first_line_indent = Cm(-0.6)
        p.paragraph_format.space_after = Pt(4)
        runs(p, f"{i}.  " + it)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear")
    s.set(qn("w:color"), "auto")
    s.set(qn("w:fill"), hex_fill)
    tcPr.append(s)


def _borders(el, tag, sides):
    """sides: {name: (size in eighths of a point, colour) or None for no line}."""
    b = OxmlElement(tag)
    for side, spec in sides.items():
        e = OxmlElement(f"w:{side}")
        if spec is None:
            e.set(qn("w:val"), "nil")
        else:
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), str(spec[0]))
            e.set(qn("w:space"), "0")
            e.set(qn("w:color"), spec[1])
        b.append(e)
    el.append(b)


def _cell_margins(t, top=50, bottom=50, side=90):
    mar = OxmlElement("w:tblCellMar")
    for name, v in (("top", top), ("bottom", bottom), ("left", side), ("right", side)):
        e = OxmlElement(f"w:{name}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    t._tbl.tblPr.append(mar)


def table(header, rows, widths=None, size=9.5):
    """A light, open table: a line above and below, hairlines between rows, no fills, no bold."""
    if doc.paragraphs:  # keep the heading or intro line on the same page as the table
        doc.paragraphs[-1].paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t._tbl.tblPr, "w:tblBorders", {
        "top": (8, "7A7A80"), "bottom": (8, "7A7A80"), "insideH": (4, "D9D9DE"),
        "left": None, "right": None, "insideV": None})
    _cell_margins(t)
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.font.size, r.font.color.rgb = Pt(size), BLUE
        c.paragraphs[0].paragraph_format.space_after = Pt(0)
        _borders(c._tc.get_or_add_tcPr(), "w:tcBorders", {"bottom": (8, "7A7A80")})
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            para = cells[i].paragraphs[0]
            r = para.add_run(v.replace("**", ""))
            r.font.size = Pt(size)
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = 1.1
            para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if len(rows) <= 12:  # short tables stay in one piece
        for row in t.rows[:-1]:
            for c in row.cells:
                for para in c.paragraphs:
                    para.paragraph_format.keep_with_next = True
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def figure(path, caption, width=15.5):
    if doc.paragraphs:  # the heading and intro line travel with their picture
        doc.paragraphs[-1].paragraph_format.keep_with_next = True
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    runs(c, caption, size=9.5, color=GREY, italic=True)
    c.paragraph_format.space_after = Pt(10)


def gap(n=1, size=11):
    for _ in range(n):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.add_run().font.size = Pt(size)


def no_borders(t):
    tbl = t._tbl
    tblPr = tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}")
        e.set(qn("w:val"), "nil")
        b.append(e)
    tblPr.append(b)


# ================================================================== 1. title page
gap(2)
P("COMPUTER SCIENCE INVESTIGATORY PROJECT", "center", size=20, color=RED).runs[0].bold = True
gap(1)
p = P("TITLE: **" + TITLE + "**", "center", size=12.5)
gap(2)
p = P("**ACADEMIC YEAR**", "center", size=12)
p.paragraph_format.space_after = Pt(0)
P("**" + YEAR + "**", "center", size=12)
gap(1)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(ICON, width=Cm(3.4))
gap(1)
P("DELHI PUBLIC SCHOOL", "center", size=16, color=GREEN).runs[0].bold = True
P("**NACHARAM, SECUNDERABAD**", "center", size=10.5)
gap(3)
p = P("SUBMITTED BY", "center", size=10, italic=True)
p.paragraph_format.space_after = Pt(2)
t = doc.add_table(rows=3, cols=2)
t.style = "Table Grid"
t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, (lab, values) in enumerate((("NAME OF THE STUDENT" if OWNER else "NAMES OF THE STUDENTS", [n for n, _ in SHOWN]),
                                   ("CLASS / SECTION", [CLASS_SECTION]),
                                   ("ROLL NO.", [r for _, r in SHOWN]))):
    left, right = t.rows[i].cells
    left.text = right.text = ""
    r = left.paragraphs[0].add_run(lab)
    r.bold, r.font.size = True, Pt(9.5)
    for k, v in enumerate(values):
        para = right.paragraphs[0] if k == 0 else right.add_paragraph()
        para.paragraph_format.space_after = Pt(0)
        para.add_run(v).font.size = Pt(10.5)
    left.width, right.width = Cm(5.5), Cm(8.5)
    t.rows[i].height = Cm(0.9)

# ================================================================== 2. certificate (one joint certificate, both students equal)
for _ in range(1):
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    gap(4)
    P("**CERTIFICATE**", "center", size=15).runs[0].underline = True
    gap(2)
    who = lambda x: f"**{x[0]}** (Roll\u00a0Number\u00a0**{x[1]}**)"   # noqa: E731
    rest = ("the computer science investigatory project titled **\u201cHealth Portfolio: A Personal Health Record for "
            "Families and Doctors\u201d** as equal partners, under the AISSCE practical course prescribed by the CBSE, "
            "in this school during the academic year " + YEAR + ".")
    if OWNER:
        p = P(f"This is to certify that {who(OWNER)} of Class **XII**, Section **B**, has designed, developed and "
              f"documented, jointly with {who(PARTNER)} of the same class, " + rest)
    else:
        p = P(f"This is to certify that {who(STUDENTS[0])} and {who(STUDENTS[1])} of Class **XII**, Section **B**, have "
              "jointly designed, developed and documented " + rest)
    p.paragraph_format.line_spacing = 2.0
    gap(4)
    t = doc.add_table(rows=2, cols=2)
    no_borders(t)
    for (i, j), lab in zip(((0, 0), (0, 1), (1, 0), (1, 1)), ("Signature of the Teacher", "Signature of the Principal",
                                                              "Signature of the Examiner",
                                                              "Signature of the Vice Principal")):
        c = t.rows[i].cells[j]
        c.text = ""
        for _ in range(3 if i else 0):
            c.add_paragraph()
        para = c.paragraphs[-1]
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.RIGHT
        rr = para.add_run(lab)
        rr.bold = True
        name = {"Signature of the Teacher": TEACHER, "Signature of the Principal": PRINCIPAL}.get(lab)
        if name:
            para.paragraph_format.space_after = Pt(2)
            para2 = c.add_paragraph()
            para2.alignment = para.alignment
            para2.add_run(name).bold = True
        t.rows[i].height = Cm(3.2)

# ================================================================== 3. acknowledgement
p = doc.add_paragraph()
p.add_run().add_break(WD_BREAK.PAGE)
gap(4)
P("**ACKNOWLEDGEMENT**", "center", size=15)
gap(1)
work = "**\u201cHealth Portfolio: A Personal Health Record for Families and Doctors\u201d**"
thanks = [
    f"We would like to express our sincere gratitude to our teacher, **{TEACHER}**, PGT Computer Science, "
    f"and to our principal, **{PRINCIPAL}**, for giving us the opportunity to work on this project, {work}. "
    "Working on it taught us a great deal about programming, databases, web design and the privacy of health "
    "information, and we are truly thankful to them.",
    "We would also like to thank our parents and friends, who supported and encouraged us, helped us test the "
    "application and helped us finish this project within the limited time frame.",
]
if OWNER:
    thanks = [
        f"I would like to express my sincere gratitude to my teacher, **{TEACHER}**, PGT Computer Science, "
        f"and to our principal, **{PRINCIPAL}**, for giving me the opportunity to work on this project, {work}. "
        "Working on it taught me a great deal about programming, databases, web design and the privacy of health "
        "information, and I am truly thankful to them.",
        f"This project was a shared effort. I thank **{PARTNER[0]}**, with whom I planned, built and tested it as an equal "
        "partner. In the chapters that follow, \u201cwe\u201d means the two of us.",
        "I would also like to thank my parents and friends, who supported and encouraged me, helped us test the "
        "application and helped us finish this project within the limited time frame.",
    ]
for text in thanks:
    p = P(text, "left", italic=True)
    p.paragraph_format.first_line_indent = Cm(1.2)
    p.paragraph_format.line_spacing = 1.8
gap(2)
for lab, value in (("Name of the Student" if OWNER else "Names of the Students", ", ".join(f"**{n}**" for n, _ in SHOWN)),
                   ("Class / Section", CLASS_SECTION),
                   ("Roll Number" if OWNER else "Roll Numbers", ", ".join(r for _, r in SHOWN)),
                   ("Signature" if OWNER else "Signatures", "")):
    p = P(f"**{lab}**\t:  {value}", "left")
    p.paragraph_format.tab_stops.add_tab_stop(Cm(5))
    p.paragraph_format.space_after = Pt(14)

# ================================================================== 4. index
p = doc.add_paragraph()
p.add_run().add_break(WD_BREAK.PAGE)
p = P("INDEX", "left", size=22)
p.runs[0].underline = True
p = doc.add_paragraph()
add_field(p.add_run(), 'TOC \\o "1-2" \\h \\z \\u')

# ================================================================== 5. abstract
H1("Abstract")
P("In most Indian homes the family\u2019s medical history is a plastic folder. It holds lab reports from three or "
  "four different labs, old prescriptions, and perhaps a discharge summary that nobody can find on the day it is "
  "needed. A new doctor has to start from what the patient remembers, and tests are done again because the last "
  "report is at home.")
P("**Health Portfolio** is our attempt to replace that folder with one web application, a single place where a "
  "person, their family and their doctors can meet around the same record. A person types in lab results or lets "
  "the app read them from a PDF. The app says whether each value is low, normal or high for that person\u2019s age and "
  "gender, and draws how it has changed. Conditions, allergies, medicines, doctor visits and documents are kept "
  "beside the results.")
P("Two features make it useful to more than one person. Family members can link their accounts: one sends a "
  "request and says how they are related, the other accepts, and from then on each can see the other\u2019s record "
  "without being able to change it. For a doctor, the app makes one link that opens a short, ordered report. The "
  "link stops working after the time the person chose, and every opening is noted.")
P("We built it with Python (Flask), MySQL, HTML, CSS and JavaScript. It uses what we learnt in Class XII, such as "
  "functions, modules, files, exceptions and connecting Python to MySQL, and it made us learn some things we had "
  "not met before, such as hashing passwords and encrypting private text.")
P("**Source code:** " + GITHUB)

# ================================================================== 6. introduction
H1("Introduction")
P("A **personal health record (PHR)** is a record of a person\u2019s health information that the person themselves "
  "keeps and controls. Unlike a hospital\u2019s own records, which stay inside that hospital, a PHR travels with the "
  "person to every doctor they see.")
P("Our first version did one small thing: you typed in a blood test value and it told you whether it was in "
  "range. Each version after that came from asking what was still annoying. Typing a whole report was slow, so the "
  "app learnt to read PDFs. One number meant little, so we added charts. Parents wanted to keep their children\u2019s "
  "records, so we added family profiles.")
P("Not every idea stayed. At one point the app had a complete hospital side, which we called the medical locker. "
  "It worked, but it made the app big and hard to explain, and in the end we took it out. The chapter on prototype "
  "development tells that story.")
P("We followed the design-thinking steps used for school AI projects: define the problem, understand the users, "
  "collect ideas, design, plan the data, then build a prototype and test it. The complete source code follows at "
  "the end of this report.")

H2("Importance of a Personal Health Record")
numbered([
    "**One place for everything** \u2013 Results, medicines, allergies and documents from every lab and doctor are "
    "kept together instead of in many folders.",
    "**Understanding results** \u2013 Each value is compared with the right reference range for the person\u2019s age "
    "and gender, and shown as LOW, NORMAL or HIGH in words, with simple guidance.",
    "**Seeing trends** \u2013 A single result says little; a chart of the last few years shows whether a value such "
    "as blood sugar is slowly rising.",
    "**Fewer repeated tests** \u2013 When a doctor can see a recent valid result, the test need not be repeated.",
    "**Looking after each other** \u2013 Linked family members can follow a parent\u2019s or partner\u2019s health "
    "without phone calls and photos of reports.",
    "**Control and privacy** \u2013 The person decides who sees the record and for how long.",
])

H2("Technologies Used")
bullets([
    "**Python 3** \u2013 The main programming language. Used for all the logic: reference-range checks, alerts, "
    "suggested check-ups, reading lab report PDFs and the sharing rules.",
    "**Flask** \u2013 A lightweight Python web framework that connects each web address (route) to a Python function.",
    "**MySQL** \u2013 The relational database that stores users, results, records, family links and share links in "
    "21 related tables.",
    "**mysql-connector-python** \u2013 Connects Python to MySQL; every query uses placeholders (%s) for safety.",
    "**HTML, CSS and JavaScript** \u2013 Build the pages, the design (light and dark mode, phone and computer layouts) "
    "and instant feedback on forms.",
    "**Supporting libraries** \u2013 pypdf (read lab report PDFs), cryptography (encryption), segno (QR code for "
    "two-step sign-in) and waitress (web server).",
])

# ================================================================== 6.1 problem definition
H1("Problem Definition")
H2("The Issue That Mattered Most")
P("Among the health problems we looked at, one stood out because it affects almost every family: **health "
  "information is scattered just when it is needed most**. It matters most for long-term (chronic) diseases, which "
  "stay silent for years and show up first in routine numbers such as blood pressure, sugar and cholesterol.")
table(["Fact", "Source"], [
    ["Non-communicable diseases killed at least 43 million people in 2021, 75% of deaths not caused by the pandemic",
     "WHO, 2025"],
    ["About 1.4 billion adults have high blood pressure, and only about 1 in 5 has it under control", "WHO, 2025"],
    ["589 million adults have diabetes, and 252 million of them do not know it", "IDF Diabetes Atlas, 2025"],
], widths=[12.5, 3.5], size=9)

H2("Problem Statement")
t = doc.add_table(rows=1, cols=1)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
c = t.rows[0].cells[0]
shade(c, "EEF4FB")
c.text = ""
runs(c.paragraphs[0], "**How might we** give every person one safe, complete health record that they control, so "
     "that their family can look out for them and their doctors can see the right history at the right moment, "
     "without repeated tests, repeated paperwork or loss of privacy?", size=11.5, color=BLUE)
c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
c.paragraphs[0].paragraph_format.space_before = Pt(6)
c.paragraphs[0].paragraph_format.space_after = Pt(6)
doc.add_paragraph().paragraph_format.space_after = Pt(0)

H2("Brainstorming: Ideas Considered")
table(["Idea", "What it would do", "Decision"], [
    ["A health-result tracker", "Store lab values and show whether each is in range", "**Built first;** it became "
     "the core of the app"],
    ["An age-based check-up planner", "List screenings and vaccines due by age", "**Replaced** by doctor visits plus "
     "check-ups suggested only when results stay off: fewer, more relevant reminders"],
    ["A hospital-side medical locker", "Hospitals ask for access with a locker number", "**Built, then removed:** it "
     "made the app large and slow to use; one doctor\u2019s report link does the job more simply"],
    ["Linked family accounts", "Family members see each other\u2019s record", "**Added,** but only after the other "
     "person accepts, with each side naming the relation"],
    ["Approval by SMS for basic phones", "Approve requests by text message", "**Postponed:** SMS costs money"],
], widths=[4, 5.5, 6.5], size=9)

H2("The Chosen Solution")
P("The best fit was a **personal health record that also explains itself**: it understands the person\u2019s "
  "results, suggests a check-up when a value keeps staying off, and is shared only with the family members and "
  "doctors the person chooses.")

# ================================================================== 6.2 users
H1("The Users")
H2("How We Studied User Needs")
P("Instead of guessing, we listed what users need from official health sources (WHO and the International Diabetes "
  "Federation) and checked the app against each item. The list had **103 needs** for personal health monitoring. "
  "Each need was marked met, partly met or missing, and the missing ones decided what to build next.")

H2("Users and Their Problems")
table(["User", "Their problems", "What Health Portfolio gives them"], [
    ["Adults with a long-term condition", "Many reports from many labs; hard to see trends; forget medicine names",
     "One record, trends, alerts, suggested check-ups"],
    ["Parents", "Children\u2019s vaccination cards and reports are kept on paper", "Children\u2019s profiles within "
     "the parent\u2019s login, handed over at 18"],
    ["Adult children and spouses", "Cannot follow an elderly parent\u2019s or partner\u2019s health",
     "Linked family accounts: both agree, then each sees the other\u2019s record"],
    ["Doctors", "Decide with incomplete information; repeat tests", "One structured doctor\u2019s report with "
     "every result and its trend"],
], widths=[3.8, 6, 6.2], size=9)

H2("Difficulties Faced by Users")
bullets([
    "Finding old reports quickly, especially before a doctor\u2019s visit.",
    "Understanding results printed in different formats and units by different labs.",
    "Remembering medicines, allergies and past illnesses when a doctor asks.",
    "Knowing when a value has been off long enough to see a doctor about it.",
    "Keeping track of the health of children, parents and partners as well as their own.",
])

H2("Empathy Map")
P("An empathy map records what a typical user **says, thinks, does and feels** (the 4 W\u2019s). This map describes "
  "a typical user drawn from our needs research; it does not quote any named person.")
figure(os.path.join(DIAG, "empathy.png"), "Figure 1: Empathy map of a typical Health Portfolio user", width=16)

# ================================================================== 7. objectives
H1("Objectives")
P("The main objective of Health Portfolio is to give every person a simple, safe and well-organised place for their "
  "health information, which they can share with family and doctors on their own terms. The specific objectives "
  "are:")
for head, pts in (
    ("Centralised, coordinated care", ["To bring a person\u2019s whole health history into one record that their "
                                       "family and doctors can use, with the person\u2019s consent.",
                                       "To reduce repeated history-taking and repeated tests."]),
    ("Organised health records", ["To store lab results, conditions, allergies, medicines and documents in a "
                                  "well-structured MySQL database.",
                                  "To let a whole lab report be entered at once, or read automatically from a PDF."]),
    ("Meaningful results", ["To compare every result with the correct reference range for the person\u2019s age and "
                            "gender and mark it LOW, NORMAL or HIGH.",
                            "To raise alerts for out-of-range values and give simple food and lifestyle guidance."]),
    ("Preventive care", ["To track sleep, exercise, water, steps and weight against healthy targets.",
                         "To keep doctor visits, and suggest a check-up when a test stays outside its optimal range."]),
    ("Family and sharing", ["To let family members link accounts only after a request is accepted, and see each "
                            "other\u2019s record read-only.",
                            "To give a doctor one structured report through a link that expires and logs every "
                            "opening."]),
    ("Security and privacy", ["To protect accounts with hashed passwords, optional two-step sign-in and lock-out "
                              "after repeated wrong passwords.",
                              "To encrypt sensitive text and documents and follow India\u2019s DPDP Act on consent."]),
    ("Ease of use", ["To provide a clean, quick interface that works on phones and computers, in light and dark "
                     "mode."]),
):
    p = P(f"**{head}:**", "left", color=BLUE)
    p.paragraph_format.space_after = Pt(2)
    bullets(pts)

# ================================================================== 6a. centralised health unit
H1("Health Portfolio: One Centralised Health Unit")
P("Looking after one person\u2019s health involves many people: the person, their family, the doctors they see and "
  "the labs that test them. Today each of them holds only a small piece of the story. Health Portfolio\u2019s central "
  "idea is that **the person\u2019s record is the one place where all of it meets**, and the person decides who can "
  "see it.")

H2("The Problem: Scattered Records and Friction in Care")
table(["Who", "Friction today, without one record"], [
    ["The person", "Carries a bag of papers, forgets old results and the exact names of medicines, and repeats the "
                   "same history to every doctor"],
    ["The doctor", "Diagnoses with incomplete information, cannot see trends, and orders tests again because old "
                   "reports are missing or hard to read"],
    ["The family", "Does not know how a parent\u2019s or partner\u2019s health is changing, or their allergies and "
                   "current medicines when it matters"],
], widths=[5, 11])

H2("How Health Portfolio Centralises Care")
P("Health Portfolio places the person at the centre and connects everyone involved in their care to one record, "
  "always through the person\u2019s choice.")
figure(os.path.join(DIAG, "hub.png"), "Figure 2: Health Portfolio as one centralised unit for a person\u2019s care",
       width=11.5)
bullets([
    "**One record for life:** results, medicines, allergies, conditions, lifestyle, doctor visits and documents are "
    "kept together, organised by date and test.",
    "**One report for doctors:** a single link opens a structured doctor\u2019s report in five sections, with results "
    "outside the range first and a trend line for every test.",
    "**Family together:** linked family members see each other\u2019s record, and parents keep their children\u2019s "
    "records until they turn 18.",
    "**Check-ups that matter:** a check-up is suggested only when a test keeps staying off, so reminders are few and "
    "relevant.",
])

H2("Seeing a Doctor With Health Portfolio")
numbered([
    "**Before the visit:** the person opens Share with a doctor, writes who the link is for, chooses how long it "
    "works (1, 7 or 30 days) and, if they want, a PIN to tell the doctor separately.",
    "**At the visit:** the doctor opens the link. The report shows the person\u2019s details, allergies, conditions and "
    "medicines, then results outside the range, then every latest result with its trend, the last 30 days of "
    "lifestyle and the documents.",
    "**Diagnosis:** the doctor sees what has changed and when, instead of a heap of papers.",
    "**No repeat test:** a recent valid result can be used instead of repeating the test.",
    "**After the visit:** the person adds the visit on the Check-ups page: the doctor, the reason, notes and the date "
    "of the next visit, which then shows under Coming up.",
    "**Access ends:** the link stops working when its time is up, or earlier if the person ends it. Every opening is "
    "listed for the person.",
])

H2("Looking After Each Other: Linked Family")
numbered([
    "**Request:** one person types the other\u2019s username, chooses how they are related (for example, "
    "\u201cRavi is my Father\u201d) and agrees that Ravi will see their record.",
    "**Accept:** nothing is shared until the other person accepts. Today shows them the request; they choose the "
    "relation from their side (the app suggests \u201cDaughter\u201d) and agree.",
    "**Monitor:** both now see each other\u2019s record, read-only, in the same layout as the doctor\u2019s report, with "
    "a quick count of results outside the range on the Family page.",
    "**Unlink:** either person can unlink at any time, and the sharing stops at once.",
])

H2("Before and After")
table(["Task", "Without Health Portfolio", "With Health Portfolio"], [
    ["Telling the doctor past history", "From memory, often incomplete", "One structured doctor\u2019s report"],
    ["Earlier lab results", "Missing papers, so tests are repeated", "Results and trends on screen"],
    ["Knowing when to see a doctor", "Guesswork, or a single worrying number", "A suggested check-up when a value "
     "stays off"],
    ["Following a parent\u2019s health", "Phone calls and photos of reports", "A linked, read-only view of their "
     "record"],
    ["After the visit", "A paper note that may be lost", "The visit and the next date on the Check-ups page"],
    ["Who has seen my report?", "No way to know", "Every opening of a link is listed"],
], widths=[4.5, 5.5, 6], size=9)

# ================================================================== 6b. benefits
H1("Benefits to the Person")
H2("For the Person")
P("The first benefit is a simple one: nothing gets lost. Results from any lab sit in the same list, in the same "
  "units, for as long as the person keeps the account. A value is never just a number either. The app says in "
  "words whether it is low, normal or high, shows how it has moved over the years, and gives short food and "
  "lifestyle advice where it is off.")
P("Seeing a doctor becomes easier too. The person sends one link instead of carrying papers and repeating the same "
  "history. If a recent result is there to be read, a test may not need to be repeated, which saves money and "
  "another needle. After the visit, the next date is written down where it will be seen.")
P("The person also stays in charge. They choose who gets a link and for how long, they can end it early, and they "
  "can unlink a family member whenever they like.")
H2("For the Family")
P("A daughter living in another city can open her father\u2019s record and see that his blood pressure has been high in "
  "his last three readings, without asking him to photograph a report. He can see hers as well. Parents keep their "
  "children\u2019s records in their own account, and at 18 the young person takes the profile over with a one-time code.")
H2("For Doctors")
P("The doctor\u2019s report always has the same five parts, in the same order: a summary with allergies, conditions and "
  "medicines; results outside the range; every latest result with its trend; lifestyle over the last 30 days; and "
  "documents. The things that matter most are on the first page.")
H2("Why Diagnosis Becomes Easier")
P("A doctor\u2019s decision is only as good as the information in front of them. Here every value has its unit, its date "
  "and the range it was compared with, and a small trend line shows whether it is climbing, falling or steady. "
  "Three slowly rising sugar results tell a doctor something that one result cannot. The app does not diagnose "
  "anything. It puts the history in order so that the doctor can.")

# ================================================================== 6c. comparison
H1("What Sets Health Portfolio Apart")
P("People already keep health information in many ways. The table compares Health Portfolio with the usual "
  "alternatives. It describes what each kind of tool typically offers; individual products differ.")
table(["Feature", "Paper files", "Photos / chat apps", "One lab\u2019s app", "Document lockers", "Fitness apps",
       "Health Portfolio"], [
    ["All records in one place", "No", "Partly", "No", "Partly", "No", "**Yes**"],
    ["Reads and explains values", "No", "No", "Partly", "No", "No", "**Yes**"],
    ["Trends across labs and years", "No", "No", "Partly", "No", "Partly", "**Yes**"],
    ["Structured report for a doctor", "No", "No", "Partly", "No", "No", "**Yes**"],
    ["Links that expire, with a view log", "No", "No", "No", "Partly", "No", "**Yes**"],
    ["Family members see each other", "No", "Partly", "No", "No", "Partly", "**Yes**"],
    ["Check-ups suggested from results", "No", "No", "No", "No", "No", "**Yes**"],
    ["Standard formats (FHIR, LOINC)", "No", "No", "Partly", "Partly", "Partly", "**Yes**"],
], widths=[4.4, 1.8, 2.1, 1.9, 2.1, 1.8, 1.9], size=8.5)
H2("Key Differences")
P("Most tools keep a report as a picture or a file. Health Portfolio reads the values inside it, so it can compare "
  "them, chart them and explain them. That one difference makes most of the others possible.")
bullets([
    "A doctor gets one ordered report instead of twenty forwarded photos.",
    "Nothing is shared by default. A family link waits until the other person accepts, and a doctor\u2019s link expires.",
    "A check-up is suggested because the person\u2019s own results have stayed off, not because of a fixed calendar.",
    "Adults, children and parents are handled in one app, each with the right kind of access.",
    "The record can be downloaded in FHIR, a format used by hospitals, so nobody is locked in to our app.",
])

# ================================================================== 8. scope
H1("Scope of the Project")
P("Health Portfolio is designed for individuals and families who want to keep their own health records and share "
  "them with their doctors.")
H2("Key Scope Areas")
numbered([
    "**Individuals and families** \u2013 Adults keep their own records and can link accounts with family members; "
    "parents can add profiles for their children, who take over their own record at 18.",
    "**Lab results and trends** \u2013 48 common tests in 8 categories (vitals, blood tests, vitamins, minerals, "
    "lipids, kidney, liver and thyroid), with charts and change since the last result.",
    "**Check-ups** \u2013 Doctor visits added by hand, and check-ups suggested by results that stay off.",
    "**Sharing with a doctor** \u2013 One read-only link to a structured report that expires, can need a PIN and can "
    "be ended at any time.",
    "**Standards** \u2013 Results carry LOINC codes and can be exported as a FHIR R4 file, so the data is not locked "
    "inside this one app.",
    "**Learning value** \u2013 The project applies Python functions, modules, exception handling, file handling and "
    "SQL in a large, real application.",
])
H2("Conclusion of Scope")
P("Health Portfolio is useful today for a single person or a whole family. It can be extended with features such "
  "as reading scanned reports, SMS reminders and Indian languages.")

# ================================================================== 9. requirements
H1("Software and Hardware Requirements")
P("The following software and hardware are needed to develop and run Health Portfolio smoothly.")
H2("1. Software Requirements")
table(["Software", "Purpose"], [
    ["Windows 10/11, Linux or macOS", "Operating system for the computer that runs the server"],
    ["Python 3.10 or later", "Programming language for the application logic"],
    ["Flask 3", "Web framework: routes, templates and sessions"],
    ["MySQL Server 8", "Database that stores all records"],
    ["mysql-connector-python", "Connects the Python program to MySQL"],
    ["pypdf, cryptography, segno, waitress", "Reading PDFs, encryption, QR codes, web server"],
    ["Any modern web browser", "Chrome, Edge, Firefox or Safari, on a computer or phone"],
    ["VS Code / IDLE", "Writing and testing the code"],
], widths=[6, 10])
H2("2. Hardware Requirements")
table(["Component", "Minimum"], [
    ["Processor", "Dual-core, 2 GHz or better"],
    ["RAM", "4 GB (8 GB recommended)"],
    ["Storage", "1 GB free space for the software and database"],
    ["Display", "Any monitor; the app also adapts to phone screens"],
    ["Internet", "Needed for installing software and for the online version"],
], widths=[6, 10])
H2("Conclusion of Requirements")
P("All the software used is free and open source, so the project can be set up at no cost on an ordinary school or "
  "home computer. The app itself needs only a web browser on the user\u2019s side.")

# ================================================================== 10. system analysis
H1("System Analysis")
P("System analysis is the study of the existing system to find its problems and decide what the new system must do. "
  "For this project it meant looking at how people manage their health records today.")
H2("1. The Existing System")
P("Today, health records are managed mostly by hand:")
bullets([
    "Paper reports get lost, damaged or left at home when they are needed.",
    "Different labs print results in different formats and units, which makes comparison difficult.",
    "Most people cannot tell from a report whether a value is a concern for their age and gender.",
    "Trends over years are invisible because old reports are not looked at together.",
    "Doctors repeat tests because they cannot see earlier results.",
    "When records are shared, by photo on a messaging app for example, there is no control over who keeps them.",
])
H2("2. Proposed System")
P("Health Portfolio solves these problems with a single, secure web application:")
bullets([
    "**Digital records:** results, medicines, allergies and documents are stored safely in MySQL.",
    "**Automatic checking:** each result is compared with the correct range and alerts are raised automatically.",
    "**PDF reading:** a lab report PDF is read and the form is filled in for the user to check before saving.",
    "**Charts and guidance:** trends, lifestyle averages and simple advice for each out-of-range result.",
    "**Check-ups:** doctor visits with next dates, and check-ups suggested by results that stay off.",
    "**Family and doctors:** linked family accounts after acceptance, and an expiring doctor\u2019s report link.",
])
H2("3. Feasibility Study")
table(["Type", "Why Health Portfolio is feasible"], [
    ["Technical", "Uses well-established, free tools (Python, Flask, MySQL); runs on an ordinary computer and is "
                  "already hosted online on a free plan"],
    ["Operational", "Simple screens and plain words; works on phones and installs like an app, so no special "
                    "training is needed"],
    ["Economic", "All software is free, and avoiding repeated tests and lost reports saves money for families"],
], widths=[3, 13])
H2("Conclusion of System Analysis")
P("The study shows that a digital, family-centred health record is needed and that Health Portfolio is "
  "technically possible, easy to use and economical. It removes the main problems of paper records while keeping "
  "the person in control of their own information.")

# ================================================================== 11. system design
H1("System Design")
P("System design describes how the proposed system is organised: how a user moves through it, how data flows, how "
  "the database is structured and which modules do which job.")
H2("1. Flowchart of Health Portfolio")
P("The flowchart shows the main path a person takes through the application.")
figure(os.path.join(DIAG, "flowchart.png"), "Figure 3: Flowchart of Health Portfolio", width=13.2)
H2("2. Data Flow Diagram (Level 1)")
P("The data flow diagram shows the three outside users (the person, linked family and a doctor), the five main "
  "processes and the data stores each one reads and writes.")
figure(os.path.join(DIAG, "dfd.png"), "Figure 4: Level 1 data flow diagram", width=15.5)
P("**How to read it:** square boxes are people outside the system, rounded boxes are the five processes, the "
  "open-ended boxes D1 to D5 are data stores (tables in MySQL), and each arrow shows which way the data moves. "
  "Every process both reads and writes its own store.")
H2("3. ER Diagram")
P("The database, named **healthcare**, has 21 tables. The ER diagram shows the most important ones and how they are "
  "linked through primary and foreign keys. For example, one user has many health records, and each health record "
  "belongs to one test type. A family link joins two users.")
figure(os.path.join(DIAG, "er.png"), "Figure 5: Entity\u2013relationship diagram (main tables)", width=15.5)
H2("4. Main Database Tables")
table(["Table", "What it stores"], [
    ["users", "Accounts and profile: name, date of birth, gender, password hash; managed_by links a child to a "
              "parent"],
    ["test_types / test_categories", "The 48 supported tests, their units and their 8 categories"],
    ["reference_ranges", "Minimum and maximum values for each test by gender and age"],
    ["health_records", "Each result: user, test, value and date (one result per test per day)"],
    ["health_alerts", "Alerts for LOW and HIGH results, and whether they are resolved"],
    ["lifestyle_records", "Daily sleep, exercise, water, steps, weight and similar measures"],
    ["conditions, allergies, medications", "The person\u2019s medical record (text stored encrypted)"],
    ["doctor_visits", "Visits the person adds: date, doctor, reason, notes, next visit (encrypted)"],
    ["family_links", "Two linked accounts, each side\u2019s relation, and whether the request was accepted"],
    ["share_links, documents", "Doctor\u2019s report links (only a hash is stored) and the encrypted document vault"],
], widths=[5.5, 10.5])
H2("5. Modules of the System")
table(["Module", "Main work"], [
    ["Accounts (app.py)", "Register, log in, two-step sign-in, lock-out, recovery code, profile"],
    ["Results (app.py, logic.py)", "Add a result or a whole lab report, work out status, alerts and trends"],
    ["Report reader (report_reader.py)", "Reads values, units and dates from a lab report PDF"],
    ["Lifestyle and check-ups (logic.py)", "Averages against targets; check-ups suggested from results"],
    ["My record (app.py)", "Conditions, allergies and medicines"],
    ["Documents (documents.py)", "Upload, check and store files encrypted"],
    ["Family (family.py)", "Link requests, acceptance, read-only views; children\u2019s profiles and handover"],
    ["Sharing (sharing.py)", "The doctor\u2019s report link, PIN, expiry and view log"],
    ["Security (fieldcrypt.py, twofactor.py)", "Encryption of sensitive fields; two-step codes"],
    ["Standards (fhir_export.py, standards.py)", "LOINC and ICD-10 codes; FHIR export and import"],
], widths=[6, 10])
H2("Conclusion of System Design")
P("Keeping the logic (logic.py) separate from the web pages and the database made the system easier to understand "
  "and to test. The clear database structure with keys and constraints keeps the data correct, for example by "
  "allowing only one result per test per day.")

# ================================================================== 11a. smart features
H1("Smart Features: How Health Portfolio Thinks")
P("Health Portfolio does more than store files: it reads, checks and explains health data. These **smart features** "
  "use clear rules and published medical models, written in Python, to turn numbers into useful advice.")
figure(os.path.join(DIAG, "smart.png"), "Figure 6: How a lab report becomes status, alerts and advice", width=13.5)
H2("Intelligent Techniques Used")
table(["Technique", "What it means", "Where Health Portfolio uses it"], [
    ["Rule-based expert system", "Decisions made by rules that encode expert knowledge",
     "Reference ranges by test, gender and age; borderline bands; alerts; guidance"],
    ["Pattern over time", "Acting on a repeated pattern, not a single value",
     "A check-up is suggested only when the newest 3 results of a test (at least 2) are all off the optimal range"],
    ["Statistical model", "A formula, fitted on large studies, that estimates a value",
     "Kidney function eGFR from creatinine (CKD-EPI, 2021)"],
    ["Pattern recognition in text", "Finding meaning in unstructured text",
     "Reading a lab report PDF: test names in different spellings, values, units and the report date"],
    ["Data validation and anomaly checks", "Catching values that cannot be right",
     "Impossible values refused; unlikely values (often unit mistakes) need confirmation"],
], widths=[4, 5, 7], size=9)
H2("How a Check-up Is Suggested")
numbered([
    "Take the newest three results of each test (at least two are needed).",
    "Check each one: is it outside the optimal range? Values in a milder, borderline band (for example, "
    "prediabetes) count too.",
    "If **all** of them are off, suggest a check-up for that kind of test, such as a diabetes check (HbA1c).",
    "Tests that lead to the same check-up are shown together, for example systolic and diastolic blood pressure.",
    "One normal result among the newest three ends the suggestion, because the value is no longer consistently off.",
])
H2("Why Clear Rules Instead of Machine Learning")
P("In health, answers must be explainable, so Health Portfolio uses transparent rules and published models instead "
  "of a trained machine-learning model:")
bullets([
    "**Every result can be explained:** the app can show exactly which range and which rule it used.",
    "**It can be checked:** the rules have automatic unit tests.",
    "**No private training data is needed:** a learning model would need thousands of real patients\u2019 records.",
])

# ================================================================== 11b. data
H1("Data Used")
P("Health data is sensitive, so every kind of data the app uses was listed with its source, its owner and the "
  "permission to use it.")
table(["Data", "Where it comes from", "Who owns it", "Permission to use"], [
    ["Results, records, lifestyle, documents", "Entered or uploaded by the person", "The person",
     "Consent recorded at sign-up (DPDP Act)"],
    ["Lab report PDFs", "The person\u2019s own labs", "The person", "Uploaded by the person"],
    ["Doctor visits", "Added by the person after a visit", "The person", "Consent at sign-up"],
    ["Family links", "A request from one person, accepted by the other", "Both people",
     "Both agree; either can unlink"],
    ["Reference ranges and guidance", "Standard published laboratory ranges", "Public medical knowledge",
     "General information"],
    ["eGFR formula", "Published research paper", "Public", "Free to use"],
    ["LOINC test codes", "Regenstrief Institute", "Regenstrief", "Free under the LOINC licence"],
    ["ICD-10 diagnosis codes", "World Health Organization", "WHO", "Public classification"],
    ["Demo data", "Made up for the demonstration", "The project", "Yes; fictional people only"],
], widths=[4.2, 4.3, 3.3, 4.2], size=9)
H2("Data Quality")
bullets([
    "Every value is stored with its unit and date; only one result per test per day is allowed.",
    "Tests carry standard **LOINC** codes and units follow **UCUM**, so other systems understand them.",
    "All 48 test codes were checked against the official LOINC list; one remembered code was wrong and was fixed.",
    "Impossible values are refused and unlikely ones must be confirmed, so typing and unit mistakes are caught.",
])
H2("Safety and Privacy of Data")
bullets([
    "Passwords and recovery codes are stored only as hashes; a doctor\u2019s link is stored only as a hash.",
    "Sensitive text and documents are encrypted with AES-256-GCM, with the key kept outside the database.",
    "A linked family member sees the record only after accepting, and only read-only; either person can unlink.",
    "Anonymised statistics hide any number under 5, so no one can be identified.",
    "The person can download, correct or delete their data, and withdraw consent at any time.",
])

# ================================================================== 11c. prototype
H1("Prototype Development")
P("Health Portfolio was built in stages. Each version was tested before the next one started.")
table(["Version", "What was added or changed"], [
    ["1 and 2", "Basic health portfolio: results, reference ranges, alerts, charts, login with lock-out"],
    ["2.1", "A whole lab report in one go, safe password recovery, input checks"],
    ["3", "Medicines, conditions and allergies, 13 more tests (48 in all)"],
    ["3.1 \u2013 3.2", "Reading lab report PDFs; installable on phones; email reminders"],
    ["4.0 \u2013 4.2", "A hospital-side \u201cmedical locker\u201d; encryption, two-step sign-in, DPDP pages; LOINC, "
                       "ICD-10 and FHIR"],
    ["5.0", "Children\u2019s profiles, share links, document vault"],
    ["Design 6.0", "A calmer design for phones and computers, light and dark mode"],
    ["6.0", "Simplified: hospital side, medicine chart and CSV options removed; one structured doctor\u2019s report; "
            "check-ups as doctor visits plus suggested check-ups; quicker pages"],
    ["6.1", "Linked family accounts: request, accept with a relation, see each other\u2019s record"],
], widths=[3, 13], size=9)
H2("Why the Hospital Locker Was Removed")
P("Version 4 added a hospital portal: hospitals asked for access with a locker number and the patient approved. It "
  "worked and passed its tests, but it made the app large, slower and harder to explain, and a real hospital "
  "would need contracts and training before it could use it. One doctor\u2019s report link gives a doctor the same "
  "information with no hospital set-up at all, so in version 6 the locker was removed and the app was renamed "
  "back to Health Portfolio. This was a design-thinking decision: test an idea, then keep only what serves the "
  "user.")
H2("Tools Used to Build the Prototype")
bullets([
    "**Python, Flask and MySQL** for the application and database.",
    "**SQLite** for the free online demonstration, with fictional data.",
    "**VS Code** to write code, and a web browser to try every page.",
    "**Automatic test scripts** written in Python: unit tests, scenario checks and an attack suite.",
    "**PythonAnywhere** to host the free demo online.",
])

# ================================================================== 12. testing
H1("Testing")
P("The application was tested at several levels so that results, privacy rules and security work correctly.")
bullets([
    "**Unit testing:** 96 automatic tests check the calculations, such as reference ranges, alerts, suggested "
    "check-ups, unit conversion and reading lab reports.",
    "**Scenario testing:** 405 checks act out real use from start to finish, such as registering, adding a lab "
    "report, adding a doctor visit, linking with a family member and sharing a report with a doctor.",
    "**Security testing:** 209 checks try to attack the app, for example by opening another person\u2019s record, "
    "accepting someone else\u2019s family request or uploading a disguised file. All of these were blocked.",
    "**Page checks:** a script opened 90 page views and looked for mistakes such as missing labels, and we looked at "
    "the main pages on phone and computer sizes.",
])
H2("Sample Test Cases")
table(["#", "Test", "Expected result", "Result"], [
    ["1", "Fasting glucose of 70 mg/dL for an adult (range 70\u201399)", "Shown as NORMAL (limits count as in range)",
     "Pass"],
    ["2", "Fasting glucose of 130 mg/dL", "Shown as HIGH; an alert is raised", "Pass"],
    ["3", "Three high TSH results in a row", "A thyroid check-up is suggested", "Pass"],
    ["4", "Then one normal TSH result", "The suggestion ends", "Pass"],
    ["5", "Five wrong passwords in a row", "Account locked for 15 minutes", "Pass"],
    ["6", "Opening a family member\u2019s record before they accept", "Not found: nothing is shared", "Pass"],
    ["7", "Another user tries to accept or cancel someone\u2019s request", "Refused", "Pass"],
    ["8", "Opening a doctor\u2019s link after it has expired", "Link refused", "Pass"],
    ["9", "Uploading a web page renamed as a PDF", "Upload refused (file checked by its content)", "Pass"],
    ["10", "A doctor visit whose next date is before the visit", "Refused with a clear message", "Pass"],
], widths=[0.8, 6, 7, 1.6], size=9)

H2("Problems Found and Improvements Made")
table(["What testing and review found", "Improvement made"], [
    ["A copied login cookie still worked after logging out (attack suite)", "Sessions are now kept on the server, "
     "so logging out ends them everywhere"],
    ["One LOINC code (vitamin E) was wrong", "Checked against the official list and corrected to 1823-4"],
    ["\u201c5,4\u201d was read as 54", "Only real thousands groups such as 7,200 are accepted"],
    ["Systolic and diastolic pressure gave two identical check-up cards", "Tests that need the same check-up are "
     "now shown together"],
    ["A Decline button inside the accept form would have sent both answers", "Each button now carries its own "
     "action, and a test proves Decline declines"],
    ["The suggested relation did not match the sender (\u201cWife\u201d suggested \u201cPartner\u201d)",
     "The suggestion now follows the sender\u2019s gender (\u201cHusband\u201d)"],
    ["Some dark-mode text was hard to read", "New text colour meets the WCAG AA contrast rule"],
], widths=[7.5, 8.5], size=9)
H2("Plan for Testing With Real Users")
P("Before real families use it, the app will be tried with a small group for three months, after an independent "
  "security test. The trial measures:")
table(["Measure", "Target"], [
    ["Families who link at least two accounts", "50% or more"],
    ["Time to make and send a doctor\u2019s report link", "Under 1 minute"],
    ["Doctors who say the report saved time", "70% or more"],
    ["Repeat tests avoided", "1 in 10 visits or more"],
    ["Survey: easy, in control, would use again", "4 out of 5 or better"],
], widths=[10, 6], size=9.5)

# ================================================================== 13. output screenshots
H1("Output Screenshots")
P("The following screens are from the working application, using fictional demo people.")
shots = [
    ("01_login.png", "Log in page"),
    ("02_today.png", "Today: the home screen with the results ring, what needs attention and what is coming up"),
    ("03_results.png", "Results: every saved result with its status"),
    ("04_history.png", "History: a chart of one test (vitamin D) over time"),
    ("05_lab_report.png", "Add a whole lab report in one go"),
    ("07_record.png", "My record: conditions, allergies and medicines"),
    ("08_checkups.png", "Check-ups: doctor visits added by the person"),
    ("08b_suggested.png", "Suggested check-ups: tests that have stayed outside the optimal range"),
    ("09_family.png", "Family: a linked family member, and a new link request"),
    ("09b_family_view.png", "Linked record: a family member\u2019s record, read-only"),
    ("10_share.png", "Share with a doctor: links to the structured doctor\u2019s report"),
]
for i, (f, cap) in enumerate(shots, 1):
    H3(cap.split(":")[0])
    figure(os.path.join(SHOTS, f), f"Screen {i}: {cap}", width=15.2)
H3("Phone view")
figure(os.path.join(SHOTS, "12_phone_today.png"), f"Screen {len(shots) + 1}: The Today screen on a phone", width=5.0)

# ================================================================== 14. advantages and limitations
H1("Advantages and Limitations")
H2("Advantages")
bullets([
    "Acts as one centralised unit, so the person, their family and their doctors work from the same record.",
    "Keeps all health records in one organised, searchable place.",
    "Explains results in plain words and shows trends that paper reports hide.",
    "Suggests a check-up only when a value keeps staying off, so reminders stay relevant.",
    "Lets family members look after each other, with consent on both sides.",
    "Saves time by reading lab report PDFs instead of typing every value.",
    "Protects data with hashed passwords, encryption and two-step sign-in.",
    "Works on phones and computers, in light and dark mode, and is built only with free software.",
])
H2("Limitations")
bullets([
    "Reference ranges differ slightly between labs; the app gives general information, not a diagnosis.",
    "Scanned or photographed reports cannot be read yet (only text PDFs).",
    "Children\u2019s results are shown without a range, because the built-in ranges are for adults.",
    "Doctor visits are typed in by the person; doctors do not write into the record directly.",
    "There are no SMS reminders, because SMS costs money; reminders are sent by email.",
    "The app is available only in English.",
])

# ================================================================== 15. conclusion
H1("Conclusion")
P("We set out to replace a folder of papers, and for a person or a family Health Portfolio now does that. Results, "
  "medicines, visits and documents are in one place. The app explains the numbers in plain words and notices when a "
  "value keeps staying off. Family members can look out for each other, and a doctor can read the whole history from "
  "a single link.")
P("The project taught us more than syntax. Joining tables, handling files and catching exceptions made sense once "
  "there was a real problem behind them. Testing surprised us most: some of our worst mistakes, such as reading "
  "\u201c5,4\u201d as 54, were in code that looked perfectly fine. The hardest decision was removing the hospital side "
  "after building it. The app is better without it, and we learnt that finishing a project also means choosing what "
  "to leave out.")
P("Above all, we learnt to treat other people\u2019s health information with care. That is why passwords are hashed, "
  "private text is encrypted, and nothing is shared until the person says so.")

H2("Future Scope")
P("Health Portfolio can be developed further in several ways:")
bullets([
    "**Reading scanned reports:** use OCR to read photos and scanned lab reports.",
    "**Reminders:** phone notifications and SMS for check-ups and doctor visits.",
    "**Family alerts:** tell a linked family member when a new result is far outside the range.",
    "**Indian languages:** Hindi, Telugu and other Indian languages.",
    "**Home readings:** several blood pressure or sugar readings a day, with time and context.",
    "**National network:** connect with India\u2019s Ayushman Bharat Digital Mission to exchange records.",
])

# ================================================================== 16. bibliography
H1("Bibliography / References")
numbered([
    "Health Portfolio source code and README \u2013 " + GITHUB,
    "CBSE Class XII Computer Science (083) Syllabus, " + YEAR + ".",
    "Sumita Arora \u2013 Computer Science with Python, Class XII, Dhanpat Rai & Co.",
    "Python documentation \u2013 https://docs.python.org/3/",
    "Flask documentation \u2013 https://flask.palletsprojects.com/",
    "MySQL 8.0 Reference Manual \u2013 https://dev.mysql.com/doc/",
    "Digital Personal Data Protection Act, 2023, and Rules, 2025 \u2013 Government of India.",
    "HL7 FHIR R4 specification \u2013 https://hl7.org/fhir/R4/",
    "LOINC (Logical Observation Identifiers Names and Codes) \u2013 https://loinc.org/",
    "World Health Organization \u2013 Noncommunicable diseases fact sheet, 2025, and Global report on hypertension, "
    "2025.",
    "International Diabetes Federation \u2013 IDF Diabetes Atlas, 11th edition, 2025.",
    "Inker L.A. et al. \u2013 New creatinine- and cystatin C-based equations to estimate GFR without race. New "
    "England Journal of Medicine, 2021.",
    "IBM EdTech Youth Challenge \u2013 AI Project Logbook (design-thinking stages).",
])

# ================================================================== 17. source code
sys.path.insert(0, HERE)
import code_listing as CL  # noqa: E402

tree = CL.load()
n_files, n_lines = CL.stats(tree)
CL.add_styles(doc)
H1("Source Code")
for text in CL.about(n_files, n_lines):
    P(text)
H2("Folders and Files")
CL.print_index(doc, add_field, tree)
CL.print_code(doc, tree)

doc.save(OUT)
print("saved", OUT)
