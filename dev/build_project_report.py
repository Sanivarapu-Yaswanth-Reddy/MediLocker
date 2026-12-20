"""Builds the CBSE computer science investigatory project report on MediLocker (Word file).

Follows the layout of a typical school investigatory project: title page, certificate,
acknowledgement, index, then the chapters. The source code chapter is left out on purpose.

    python dev/build_project_report.py <screenshots folder> <diagrams folder> <output .docx>

Then dev/finish_project_report.ps1 opens it in Word, fills in the index and saves the PDF.
"""
import os
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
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
TITLE = "MEDILOCKER: A PERSONAL HEALTH RECORD AND MEDICAL LOCKER"
STUDENTS = [("S. Yaswanth Reddy", "27"), ("V. Chandrahas Varma", "32")]
CLASS_SECTION = "XII - B"
GITHUB = "https://github.com/Sanivarapu-Yaswanth-Reddy/MediLocker"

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
        runs(p, it)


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
for i, (lab, values) in enumerate((("NAMES OF THE STUDENTS", [n for n, _ in STUDENTS]),
                                   ("CLASS / SECTION", [CLASS_SECTION]),
                                   ("ROLL NO.", [r for _, r in STUDENTS]))):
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
    (n1, r1), (n2, r2) = STUDENTS
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    gap(4)
    P("**CERTIFICATE**", "center", size=15).runs[0].underline = True
    gap(2)
    p = P(f"This is to certify that **{n1}** (Roll\u00a0Number\u00a0**{r1}**) and **{n2}** (Roll\u00a0Number\u00a0**{r2}**) of Class "
          "**XII**, Section **B**, have jointly designed, developed and documented the computer science investigatory "
          "project titled **\u201cMediLocker: A Personal Health Record and Medical Locker\u201d** as equal partners, "
          "under the AISSCE practical course prescribed by the CBSE, in this school during the academic year "
          + YEAR + ".")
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
        t.rows[i].height = Cm(3.2)

# ================================================================== 3. acknowledgement
p = doc.add_paragraph()
p.add_run().add_break(WD_BREAK.PAGE)
gap(4)
P("**ACKNOWLEDGEMENT**", "center", size=15)
gap(1)
for text in (
    "We would like to express our sincere gratitude to our teacher, ________________, PGT Computer Science, "
    "and to our principal, ________________, for giving us the opportunity to work on this project, "
    "\u201cMediLocker: A Personal Health Record and Medical Locker\u201d. Working on it taught us a great deal about "
    "programming, databases, web design and the privacy of health information, and we are truly thankful to them.",
    "We would also like to thank our parents and friends, who supported and encouraged us, helped us test the "
    "application and helped us finish this project within the limited time frame.",
):
    p = P(text, "left", italic=True)
    p.paragraph_format.first_line_indent = Cm(1.2)
    p.paragraph_format.line_spacing = 1.8
gap(2)
for lab, value in (("Names of the Students", ", ".join(n for n, _ in STUDENTS)),
                   ("Class / Section", CLASS_SECTION),
                   ("Roll Numbers", ", ".join(r for _, r in STUDENTS)),
                   ("Signatures", "")):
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
P("Most families in India keep their medical history as a pile of paper: lab reports in a folder, prescriptions in "
  "a drawer and discharge summaries that are lost when they are needed most. When a patient visits a new doctor or "
  "reaches a hospital in an emergency, the doctor often has no reliable record of earlier results, allergies or "
  "medicines, so tests are repeated and important details are missed.")
P("This project, **MediLocker**, is a web application that works as one **centralised health unit** for a "
  "person: a personal health record and a secure \u201cmedical locker\u201d, in the spirit of DigiLocker. A person can save lab results, read them straight from a "
  "lab report PDF, see whether each value is low, normal or high for their age and gender, follow trends over time, "
  "keep a record of conditions, allergies and medicines, and store documents. Every person gets a 12-digit "
  "**MediLocker number**. A hospital can use it to ask for access, but it can see the record only after the patient "
  "approves, only the parts approved, and only for a limited time. Every look is logged for the patient.")
P("The aim is to remove the friction between a person, their doctors and the hospital staff who coordinate their "
  "care. Instead of searching for old papers, repeating their history and repeating tests, the person shares one "
  "complete, good-quality record in seconds. The doctor can make a faster, better-informed diagnosis and write the "
  "visit back into the same locker, so the person\u2019s health history keeps growing in one place.")
P("The application is built with **Python** (Flask), **MySQL**, and **HTML, CSS and JavaScript**. It demonstrates "
  "the CBSE Computer Science concepts of functions, modules, file handling, exception handling and Python–MySQL "
  "connectivity on a real-world problem, and adds password hashing, encryption and consent so that sensitive health "
  "data is handled responsibly. A free demonstration version runs online, and the app can be installed on a phone "
  "like an ordinary app.")
P("**Source code:** " + GITHUB)

# ================================================================== 6. introduction
H1("Introduction")
P("A **personal health record (PHR)** is a record of a person’s health information that the person themselves "
  "keeps and controls. Unlike a hospital’s own records, which stay inside that hospital, a PHR travels with the "
  "patient. India’s Ayushman Bharat Digital Mission (ABDM) is building the national system for this, with the ABHA "
  "health ID, and MediLocker is designed to fit the same ideas.")
P("MediLocker began as a simple “health portfolio”: a place to type in blood test values and see whether "
  "they were in range. Over several versions it grew into a complete locker: lab report reading, lifestyle tracking, "
  "check-up reminders, family profiles, document storage, safe sharing with a doctor and a consent-based hospital "
  "portal. The design follows the principles of well-known phone apps so that it is calm and simple to use for "
  "people of every age.")
P("The project followed the **design-thinking** steps used for school AI projects, so that what was built came "
  "from real needs rather than guesses:")
numbered([
    "**Define the problem** and write a clear problem statement.",
    "**Understand the users:** who they are, what troubles them, and an empathy map.",
    "**Brainstorm** ideas and choose the best-fit solution.",
    "**Design** how people will use it, including the app\u2019s smart features.",
    "**Plan the data:** where it comes from, who owns it, and how it is kept safe.",
    "**Build a prototype** in stages, then **test** it and improve it.",
])

H2("Importance of a Personal Health Record")
numbered([
    "**One place for everything** – Results, medicines, allergies and documents from every lab and hospital are "
    "kept together instead of in many folders.",
    "**Understanding results** – Each value is compared with the right reference range for the person’s age "
    "and gender, and shown as LOW, NORMAL or HIGH in words, with simple guidance.",
    "**Seeing trends** – A single result says little; a chart of the last few years shows whether a value such as "
    "blood sugar is slowly rising.",
    "**Fewer repeated tests** – When a doctor can see a recent valid result, the test need not be repeated, saving "
    "money and time.",
    "**Safety in emergencies** – Blood group, allergies and current medicines are available when they matter most.",
    "**Patient control and privacy** – The patient decides who sees what, for how long, and can see every access.",
])

H2("Technologies Used")
bullets([
    "**Python 3** – The main programming language. Used for all the logic: reference-range checks, alerts, "
    "check-up plans, reading lab report PDFs and the consent rules.",
    "**Flask** – A lightweight Python web framework that connects each web address (route) to a Python function.",
    "**MySQL** – The relational database that stores users, results, records, hospitals and the access log in 32 "
    "related tables.",
    "**mysql-connector-python** – Connects Python to MySQL; every query uses placeholders (%s) for safety.",
    "**HTML, CSS and JavaScript** – Build the pages, the design (light and dark mode, phone and computer layouts) "
    "and instant feedback on forms.",
    "**Supporting libraries** – pypdf (read lab report PDFs), cryptography (encryption), segno (QR codes) and "
    "waitress (web server).",
])

H2("Conclusion of Introduction")
P("MediLocker is not just a school exercise; it is a practical answer to a real problem faced by families and "
  "hospitals: health information that is scattered when it should be in one place. It brings together programming logic, database design and an understanding of privacy, and shows how "
  "the concepts learnt in the CBSE syllabus can be used to build software that people can actually use.")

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
    ["India has created about 94 crore ABHA health accounts for linking records", "ABDM, 2026"],
], widths=[12.5, 3.5], size=9)

H2("Problem Statement")
t = doc.add_table(rows=1, cols=1)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
c = t.rows[0].cells[0]
shade(c, "EEF4FB")
c.text = ""
runs(c.paragraphs[0], "**How might we** give every person one safe, complete health record that they control, so "
     "that their doctors and hospitals can see the right history at the right moment, without repeated tests, "
     "repeated paperwork or loss of privacy?", size=11.5, color=BLUE)
c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
c.paragraphs[0].paragraph_format.space_before = Pt(6)
c.paragraphs[0].paragraph_format.space_after = Pt(6)
doc.add_paragraph().paragraph_format.space_after = Pt(0)

H2("Brainstorming: Ideas Considered")
table(["Idea", "What it would do", "Decision"], [
    ["A health-result tracker", "Store lab values and show whether each is in range", "**Built first;** it became "
     "the core of the app"],
    ["A reminder and check-up planner", "Tell people which tests and vaccines are due", "**Added,** with a personal "
     "check-up plan and email reminders"],
    ["Open access by number", "Any hospital could open a record with the person\u2019s number", "**Rejected:** a number "
     "is not a secret, so anyone at any hospital could read anyone\u2019s history"],
    ["A separate national medical ID", "A new ID and hospital codes, like DigiLocker", "**Changed:** India\u2019s ABHA "
     "already exists, so MediLocker keeps its own number for the demo and links to ABHA"],
    ["Approval by SMS for basic phones", "Approve hospital requests by text message", "**Postponed:** SMS costs "
     "money; one-time codes and guardians are used instead"],
], widths=[4, 5.5, 6.5], size=9)

H2("The Chosen Solution")
P("The best fit was a **personal health locker that also explains itself**. It understands the person\u2019s "
  "results, and lets hospitals in only with the person\u2019s approval, for chosen parts and a limited time.")

# ================================================================== 6.2 users
H1("The Users")
H2("How We Studied User Needs")
P("Instead of guessing, we listed what users need from official health sources (WHO, the International Diabetes "
  "Federation and ABDM) and checked the app against each item. The first list had **103 needs** for personal "
  "health monitoring; the second had **44 needs** for the MediLocker idea, covering patients, guardians, hospitals, "
  "the government and security. Each need was marked met, partly met or missing, and the missing ones decided what "
  "to build next (see Testing).")

H2("Users and Their Problems")
table(["User", "Their problems", "What MediLocker gives them"], [
    ["Adults with a long-term condition", "Many reports from many labs; hard to see trends; forget medicine names",
     "One record, trends, medicine chart, alerts"],
    ["Parents", "Children\u2019s vaccination cards and reports are kept on paper", "Children\u2019s lockers within the "
     "parent\u2019s login, handed over at 18"],
    ["Adult children of elderly parents", "Cannot answer doctors\u2019 questions about a parent\u2019s history",
     "Guardian role: approve requests and act as emergency contact"],
    ["Doctors", "Decide with incomplete information; repeat tests", "Approved view of history and trends; "
     "signed visit notes"],
    ["Hospital desk and management", "Re-registration, chasing records, loose papers, audits",
     "Look-up by number, time-limited access, access log, repeat-test count"],
    ["Health departments", "Need population numbers, never personal files", "Anonymised counts that hide any number "
     "under 5"],
], widths=[3.8, 6, 6.2], size=9)

H2("Difficulties Faced by Users")
bullets([
    "Finding old reports quickly, especially in an emergency.",
    "Understanding results printed in different formats and units by different labs.",
    "Remembering medicines, allergies and past illnesses when a doctor asks.",
    "Paying for and waiting for tests that were done only recently elsewhere.",
    "Not knowing who has seen their medical information.",
    "Managing the health of children and elderly parents as well as their own.",
])

H2("Empathy Map")
P("An empathy map records what a typical user **says, thinks, does and feels** (the 4 W\u2019s). This map describes "
  "a typical user drawn from our needs research; it does not quote any named person.")
figure(os.path.join(DIAG, "empathy.png"), "Figure 1: Empathy map of a typical MediLocker user", width=16)

# ================================================================== 7. objectives
H1("Objectives")
P("The main objective of MediLocker is to give every person a simple, safe and well-organised place for their "
  "health information, which they can share with doctors on their own terms. The specific objectives are:")
for head, pts in (
    ("Centralised, coordinated care", ["To bring a person\u2019s whole health history into one locker that doctors "
                                       "and hospitals can use, with consent, to give better care.",
                                       "To reduce the friction of repeated registration, repeated history-taking and "
                                       "repeated tests between the person, the doctor and hospital management."]),
    ("Organised health records", ["To store lab results, conditions, allergies, medicines and documents for each "
                                  "person in a well-structured MySQL database.",
                                  "To let a whole lab report be entered at once, or read automatically from a PDF."]),
    ("Meaningful results", ["To compare every result with the correct reference range for the person’s age and "
                            "gender and mark it LOW, NORMAL or HIGH.",
                            "To raise alerts for out-of-range values and give simple food and lifestyle guidance."]),
    ("Preventive care", ["To track sleep, exercise, water, steps and weight against healthy targets.",
                         "To build a personal check-up plan with due dates and estimate heart and stroke risk."]),
    ("Consent-based sharing", ["To give each person a MediLocker number and QR card for use at hospitals.",
                               "To allow hospital access only with the patient’s approval, limited to chosen "
                               "sections and hours, with every access logged."]),
    ("Security and privacy", ["To protect accounts with hashed passwords, optional two-step sign-in and lock-out after "
                              "repeated wrong passwords.",
                              "To encrypt sensitive text and documents and follow India’s DPDP Act on consent."]),
    ("Ease of use", ["To provide a clean interface that works on phones and computers, in light and dark mode, with "
                     "key pages in Hindi."]),
):
    p = P(f"**{head}:**", "left", color=BLUE)
    p.paragraph_format.space_after = Pt(2)
    bullets(pts)

# ================================================================== 6a. centralised health unit
H1("MediLocker: One Centralised Health Unit")
P("Looking after one person’s health involves many people: the person, their family, the doctors they see, "
  "the labs that test them, and the hospital staff who register them, arrange tests and keep files. Today each of "
  "them holds only a small piece of the story. MediLocker’s central idea is that **the person’s locker is the "
  "one place where all of it meets**, and the person decides who can open it.")

H2("The Problem: Scattered Records and Friction in Care")
table(["Who", "Friction today, without one record"], [
    ["The person", "Carries a bag of papers, forgets old results and the exact names of medicines, and repeats the "
                   "same history at every counter"],
    ["The doctor", "Diagnoses with incomplete information, cannot see trends, and orders tests again because old "
                   "reports are missing or hard to read"],
    ["Hospital management and desk staff", "Register the person again, phone relatives or other hospitals for "
                                           "records, and file loose papers that are later lost"],
    ["The family", "In an emergency, does not know the person’s blood group, allergies or current medicines"],
], widths=[5, 11])

H2("How MediLocker Centralises Care")
P("MediLocker places the person at the centre and connects everyone involved in their care to one record, always "
  "through the person’s consent.")
figure(os.path.join(DIAG, "hub.png"), "Figure 2: MediLocker as one centralised unit for a person’s care", width=11.5)
bullets([
    "**One record for life:** results, medicines, allergies, conditions, lifestyle, check-ups and documents are kept "
    "together, organised by date and test.",
    "**One number:** a 12-digit MediLocker number and QR card identify the person at any hospital that uses the "
    "system. A check digit catches a mistyped number.",
    "**One consent step:** the person approves a hospital’s request on their phone, choosing which sections and "
    "for how long.",
    "**Two-way:** doctors do not just read the record; they add signed visit records, so the history stays "
    "complete after every visit.",
])

H2("A Hospital Visit With MediLocker")
numbered([
    "**At the desk:** the person shows their MediLocker number or QR card. Before approval, staff see only a hint "
    "such as “R\u2022\u2022\u2022, Male, 58”, never the record.",
    "**Request:** the desk sends a request stating the purpose, the sections needed (emergency summary, lab results, "
    "medicines and conditions, lifestyle, earlier hospital records) and the time needed (2 hours, 24 hours or 7 days).",
    "**Approval:** the person approves on their phone, or reads out a one-time code. A guardian, such as a son or "
    "daughter, can approve for an elderly parent.",
    "**Diagnosis:** the doctor sees the approved sections at once: blood group, allergies, current medicines, "
    "conditions and every lab result with its trend line.",
    "**No repeat test:** if a recent result is still valid, the doctor marks it “Used, no repeat test”, which "
    "saves the person a test and the hospital a lab slot. The app counts how often this happens.",
    "**After the visit:** the doctor writes a visit record (diagnosis, treatment, follow-up) straight into the "
    "person’s locker. It is sealed so that any later change shows up. History told in person is saved too, with "
    "who said it.",
    "**Access ends:** access closes by itself when the time is up, or earlier if the person ends it. Every look is "
    "listed in the person’s access log.",
])
P("**In an emergency**, when the person cannot approve, a doctor can open the emergency summary only, for four "
  "hours. They must write a reason and a second staff member must confirm. The person and their guardians are told, "
  "and the hospital administrator reviews every such use.")

H2("Before and After")
table(["Task", "Without MediLocker", "With MediLocker"], [
    ["Registering at a new hospital", "Fill in forms and repeat details", "Show the MediLocker number or QR card"],
    ["Telling the doctor past history", "From memory, often incomplete", "Doctor sees the approved record"],
    ["Earlier lab results", "Missing papers, so tests are repeated", "Results and trends on screen; valid ones reused"],
    ["Allergies in an emergency", "Unknown if the person cannot speak", "Emergency summary, with safeguards"],
    ["After the visit", "A paper note that may be lost", "A signed visit record in the locker"],
    ["Seeing a specialist", "Carry or photograph every report", "Send a share link that expires"],
    ["Who has seen my data?", "No way to know", "A full access log"],
], widths=[4.5, 5.5, 6], size=9)

# ================================================================== 6b. benefits
H1("Benefits to the Person")
H2("For the Person")
bullets([
    "**Peace of mind:** the whole health history is in one safe place, on the phone, at any time.",
    "**Understanding their own health:** results are explained in plain words, with trends and simple guidance.",
    "**Faster, smoother hospital visits:** no forms to repeat, no papers to carry and no history to recite.",
    "**Fewer tests and lower costs:** valid recent results can be reused instead of repeated.",
    "**Staying on track:** a personal check-up plan, medicine chart, heart risk estimate and email reminders.",
    "**Control:** they decide who sees what and for how long, can end access at any time, and see every look.",
    "**Privacy:** sensitive notes and documents are encrypted, and records can be marked private.",
])
H2("For the Family")
bullets([
    "Parents keep their children’s records in the same app; at 18 the young person takes over their own locker.",
    "Grown-up children can act as guardians for elderly parents and answer hospital requests for them.",
    "In an emergency, the important facts are available without searching the house for papers.",
])
H2("For Doctors")
bullets([
    "A complete, organised and trustworthy history before the consultation begins.",
    "Trend charts that show whether a value is rising or falling, not just today’s number.",
    "Less time spent on paperwork and repeat tests, and more on diagnosis and treatment.",
    "Visit notes stored where the patient’s next doctor can find them, with consent.",
])
H2("Why Diagnosis Becomes Easier")
P("A doctor’s decision is only as good as the information in front of them. MediLocker gives a **quality "
  "record** rather than a heap of files. Every value has its unit, date and reference range. Tests carry standard "
  "LOINC codes. Trends are drawn as charts, and medicine start and stop dates appear next to the results they may "
  "have affected. Doctors’ notes are signed, and history told in person shows who gave it. The doctor spends less "
  "time searching and more time treating.")
H2("For Hospital Management")
bullets([
    "Quicker registration and fewer phone calls to chase records from other hospitals.",
    "Clear rules: role-based staff accounts, time-limited access and a complete access log for audits.",
    "A measurable result: the count of repeat tests avoided shows the value of the system.",
    "Consent records that follow India’s Digital Personal Data Protection (DPDP) Act.",
])

# ================================================================== 6c. comparison
H1("What Sets MediLocker Apart")
P("People already keep health information in many ways. The table compares MediLocker with the usual "
  "alternatives. It describes what each kind of tool typically offers; individual products differ.")
table(["Feature", "Paper files", "Photos / chat apps", "One lab’s app", "Document lockers", "Fitness apps",
       "MediLocker"], [
    ["All records in one place", "No", "Partly", "No", "Partly", "No", "**Yes**"],
    ["Reads and explains values", "No", "No", "Partly", "No", "No", "**Yes**"],
    ["Trends across labs and years", "No", "No", "Partly", "No", "Partly", "**Yes**"],
    ["Hospital access with consent", "No", "No", "No", "Partly", "No", "**Yes**"],
    ["Time limits and access log", "No", "No", "No", "No", "No", "**Yes**"],
    ["Doctors write back signed notes", "No", "No", "No", "No", "No", "**Yes**"],
    ["Safe emergency access", "No", "No", "No", "No", "No", "**Yes**"],
    ["Family and guardians", "No", "No", "Partly", "No", "No", "**Yes**"],
    ["Standard formats (FHIR, LOINC)", "No", "No", "Partly", "Partly", "Partly", "**Yes**"],
], widths=[4.4, 1.8, 2.1, 1.9, 2.1, 1.8, 1.9], size=8.5)
H2("Key Differences")
numbered([
    "**Consent comes first.** Hospitals cannot simply look a person up. They ask, and the person chooses the "
    "sections and the hours. Access ends by itself and every look is logged.",
    "**It understands, not just stores.** Other lockers keep a file as it is. MediLocker reads the values, checks "
    "them against ranges for the person’s age and gender, raises alerts and draws trends.",
    "**Care flows both ways.** Doctors add signed visit records, so the record grows richer after every visit "
    "instead of being copied around.",
    "**Ready for emergencies, but safe.** Emergency access shows only the essentials, needs two staff members and "
    "a written reason, and always tells the person.",
    "**Made for families.** Children’s lockers, a handover at 18 and guardians for elders, all within one login.",
    "**Not locked in.** FHIR export, LOINC codes and an ABHA number field mean the data can move to India’s "
    "national ABDM network and to other systems.",
    "**Private by design.** Passwords are hashed, sensitive text and files are encrypted, private records stay "
    "hidden from hospitals unless the person allows them, and the app follows the DPDP Act.",
    "**Simple for everyone.** It installs on a phone like an app, uses large buttons and plain words, has key "
    "pages in Hindi, and is built on free software.",
])

# ================================================================== 8. scope
H1("Scope of the Project")
P("MediLocker is designed for individuals and families who want to keep their own health records, and for small "
  "clinics and hospitals that need to see a patient’s history with the patient’s consent.")
H2("Key Scope Areas")
numbered([
    "**Individuals and families** – Adults keep their own records; parents can add profiles for their children, "
    "who take over their own record at 18 with a one-time handover code.",
    "**Lab results and trends** – 48 common tests in 8 categories (vitals, blood tests, vitamins, minerals, "
    "lipids, kidney, liver and thyroid), with charts and change since the last result.",
    "**Clinics and hospitals** – A hospital portal where staff find a patient by MediLocker number, request "
    "access, view only the approved sections and add signed visit records.",
    "**Sharing with a doctor or carer** – A read-only link that expires, can need a PIN and can be ended at any "
    "time.",
    "**Standards** – Results carry LOINC codes and can be exported as a FHIR R4 file, the format used by ABDM, so "
    "the data is not locked inside this one app.",
    "**Learning value** – The project applies Python functions, modules, exception handling, file handling and "
    "SQL in a large, real application.",
])
H2("Conclusion of Scope")
P("MediLocker is useful today for a single person or family, and its design allows it to grow into a service for "
  "clinics and, later, to connect with the national ABDM network. The scope can be extended with features such as "
  "reading scanned reports, SMS reminders and more Indian languages.")

# ================================================================== 9. requirements
H1("Software and Hardware Requirements")
P("The following software and hardware are needed to develop and run MediLocker smoothly.")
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
  "home computer. The app itself needs only a web browser on the user’s side.")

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
P("MediLocker solves these problems with a single, secure web application:")
bullets([
    "**Digital records:** results, medicines, allergies and documents are stored safely in MySQL.",
    "**Automatic checking:** each result is compared with the correct range and alerts are raised automatically.",
    "**PDF reading:** a lab report PDF is read and the form is filled in for the user to check before saving.",
    "**Charts and guidance:** trends, lifestyle averages and simple advice for each out-of-range result.",
    "**Consent:** hospitals see records only with approval, for a limited time, and every access is logged.",
    "**Safe sharing:** expiring, revocable share links instead of forwarding photos.",
])
H2("3. Feasibility Study")
table(["Type", "Why MediLocker is feasible"], [
    ["Technical", "Uses well-established, free tools (Python, Flask, MySQL); runs on an ordinary computer and is "
                  "already hosted online on a free plan"],
    ["Operational", "Simple screens with large buttons and plain words; works on phones and installs like an app, so "
                    "no special training is needed"],
    ["Economic", "All software is free, and avoiding repeated tests and lost reports saves money for families and "
                 "hospitals"],
], widths=[3, 13])
H2("Conclusion of System Analysis")
P("The study shows that a digital, consent-based health locker is needed and that MediLocker is technically "
  "possible, easy to use and economical. It removes the main problems of paper records while keeping the patient "
  "in control of their own information.")

# ================================================================== 11. system design
H1("System Design")
P("System design describes how the proposed system is organised: how a user moves through it, how data flows, how "
  "the database is structured and which modules do which job.")
H2("1. Flowchart of MediLocker")
P("The flowchart shows the main path a patient takes through the application.")
figure(os.path.join(DIAG, "flowchart.png"), "Figure 3: Flowchart of MediLocker (patient side)", width=13.2)
H2("2. Data Flow Diagram (Level 1)")
P("The data flow diagram shows the three outside users (patient, hospital staff, and a doctor or carer), the five "
  "main processes and the data stores each one reads and writes.")
figure(os.path.join(DIAG, "dfd.png"), "Figure 4: Level 1 data flow diagram", width=15.5)
P("**How to read it:** square boxes are people outside the system, rounded boxes are the five processes, the "
  "open-ended boxes D1 to D5 are data stores (tables in MySQL), and each arrow shows which way the data moves. "
  "Every process both reads and writes its own store.")
H2("3. ER Diagram")
P("The database, named **healthcare**, has 32 tables. The ER diagram shows the most important ones and how they are "
  "linked through primary and foreign keys. For example, one user has many health records, and each health record "
  "belongs to one test type.")
figure(os.path.join(DIAG, "er.png"), "Figure 5: Entity–relationship diagram (main tables)", width=15.5)
H2("4. Main Database Tables")
table(["Table", "What it stores"], [
    ["users", "Accounts and profile: name, date of birth, gender, password hash, MediLocker number"],
    ["test_types / test_categories", "The 48 supported tests, their units and their 8 categories"],
    ["reference_ranges", "Minimum and maximum values for each test by gender and age"],
    ["health_records", "Each result: user, test, value and date (one result per test per day)"],
    ["health_alerts", "Alerts for LOW and HIGH results, and whether they are resolved"],
    ["lifestyle_records", "Daily sleep, exercise, water, steps, weight and similar measures"],
    ["conditions, allergies, medications", "The person’s medical record (text stored encrypted)"],
    ["hospitals, staff", "Hospitals, their codes and their staff accounts with roles"],
    ["access_requests, access_log", "Hospital requests, the patient’s decision and every access"],
    ["share_links, documents", "Links shared with a doctor or carer, and the encrypted document vault"],
], widths=[5.5, 10.5])
H2("5. Modules of the System")
table(["Module", "Main work"], [
    ["Accounts (app.py)", "Register, log in, two-step sign-in, lock-out, recovery code, profile"],
    ["Results (app.py, logic.py)", "Add a result or a whole lab report, work out status, alerts and trends"],
    ["Report reader (report_reader.py)", "Reads values, units and dates from a lab report PDF"],
    ["Lifestyle and check-ups (logic.py)", "Averages against targets, check-up plan, heart risk score"],
    ["My record (app.py)", "Conditions, allergies, medicines, medicine chart"],
    ["Documents (documents.py)", "Upload, check and store files encrypted"],
    ["MediLocker (medilocker.py)", "Locker number, QR card, hospital requests, approvals, access log"],
    ["Sharing and family (sharing.py, family.py)", "Share links with a doctor; children’s profiles"],
    ["Security (fieldcrypt.py, twofactor.py)", "Encryption of sensitive fields; two-step codes"],
    ["Standards (fhir_export.py, standards.py)", "LOINC codes and FHIR export and import"],
], widths=[6, 10])
H2("Conclusion of System Design")
P("Keeping the logic (logic.py) separate from the web pages and the database made the system easier to understand "
  "and to test. The clear database structure with keys and constraints keeps the data correct, for example by "
  "allowing only one result per test per day.")

# ================================================================== 11a. smart features
H1("Smart Features: How MediLocker Thinks")
P("MediLocker does more than store files: it reads, checks and explains health data. These **smart features** "
  "use clear rules and published medical models, written in Python, to turn numbers into useful advice.")
figure(os.path.join(DIAG, "smart.png"), "Figure 6: How a lab report becomes status, alerts and advice", width=13.5)
H2("Intelligent Techniques Used")
table(["Technique", "What it means", "Where MediLocker uses it"], [
    ["Rule-based expert system", "Decisions made by rules that encode expert knowledge",
     "Reference ranges by test, gender and age; borderline bands; alerts; guidance; the check-up plan"],
    ["Statistical prediction model", "A formula, fitted on large studies, that estimates a risk",
     "10-year heart and stroke risk (Framingham, 2008); kidney function eGFR (CKD-EPI, 2021)"],
    ["Pattern recognition in text", "Finding meaning in unstructured text",
     "Reading a lab report PDF: test names in different spellings, values, units and the report date"],
    ["Data validation and anomaly checks", "Catching values that cannot be right",
     "Impossible values refused; unlikely values (often unit mistakes) need confirmation"],
    ["Trend analysis", "Studying how values change over time",
     "Change since the last result, charts, and medicine start and stop dates beside results"],
], widths=[4, 5, 7], size=9)
H2("Why Clear Rules Instead of Machine Learning")
P("In health, answers must be explainable, so MediLocker uses transparent rules and published models instead of "
  "a trained machine-learning model:")
bullets([
    "**Every result can be explained:** the app can show exactly which range and which rule it used.",
    "**It can be checked:** the heart risk formula reproduces the published worked example (10.5%) in a unit test.",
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
    ["Hospital visit records", "Written by the treating doctor", "Kept in the person\u2019s locker",
     "Only during access the person approved"],
    ["Reference ranges and guidance", "Standard published laboratory ranges", "Public medical knowledge",
     "General information"],
    ["Heart risk and eGFR formulas", "Published research papers", "Public", "Free to use"],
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
    "Passwords and recovery codes are stored only as hashes.",
    "Sensitive text and documents are encrypted with AES-256-GCM, with the key kept outside the database.",
    "Hospitals see only approved sections, for a limited time; every access is logged for the person.",
    "Anonymised statistics hide any number under 5, so no one can be identified.",
    "The person can download, correct or delete their data, and withdraw consent at any time.",
])

# ================================================================== 11c. prototype
H1("Prototype Development")
P("MediLocker was built in stages. Each version was tested before the next one started.")
table(["Version", "What was added"], [
    ["1 and 2", "Basic health portfolio: results, reference ranges, alerts, charts, login with lock-out"],
    ["2.1", "A whole lab report in one go, safe password recovery, input checks"],
    ["3", "Medicines, conditions and allergies, check-up plan, heart risk, 13 more tests (48 in all)"],
    ["3.1 \u2013 3.2", "Reading lab report PDFs; installable on phones; email reminders"],
    ["4.0", "MediLocker: numbers and QR cards, hospital portal, consent, access log, guardians, emergency access"],
    ["4.1", "Encryption, two-step sign-in, DPDP privacy notice and data rights, attack testing"],
    ["4.2", "Health data standards: LOINC, ICD-10, FHIR export and import, ABHA number"],
    ["5.0", "Family profiles, share links, document vault, Hindi, pilot kit"],
    ["Design 6.0", "A calmer, Apple-style design for phones and computers, light and dark mode"],
], widths=[3, 13], size=9)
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
    "**Unit testing:** 121 automatic tests check the calculations, such as reference ranges, alerts, check-up "
    "plans, unit conversion and the MediLocker number’s check digit.",
    "**Scenario testing:** 526 checks act out real use from start to finish, such as registering, adding a lab report, "
    "approving a hospital request and sharing a record.",
    "**Security testing:** 438 checks try to attack the app, for example by opening another person’s record, "
    "reusing a logged-out session or uploading a disguised file. All of these were blocked.",
    "**Design checks:** every page was checked on phone and computer sizes, and every colour pair was checked for "
    "readable contrast.",
])
H2("Sample Test Cases")
table(["#", "Test", "Expected result", "Result"], [
    ["1", "Fasting glucose of 70 mg/dL for an adult (range 70–99)", "Shown as NORMAL (limits count as in range)", "Pass"],
    ["2", "Fasting glucose of 130 mg/dL", "Shown as HIGH; an alert is raised", "Pass"],
    ["3", "A newer, normal glucose result is added", "The earlier alert closes by itself", "Pass"],
    ["4", "Five wrong passwords in a row", "Account locked for 15 minutes", "Pass"],
    ["5", "A MediLocker number with one digit mistyped", "Rejected by the check digit", "Pass"],
    ["6", "Hospital opens a record without approval", "Access refused", "Pass"],
    ["7", "Changing the record number in the web address", "Another user’s data is never shown", "Pass"],
    ["8", "Opening a share link after it has expired", "Link refused", "Pass"],
    ["9", "Uploading a web page renamed as a PDF", "Upload refused (file checked by its content)", "Pass"],
    ["10", "One value in a lab report is impossible", "Nothing from that report is saved", "Pass"],
], widths=[0.8, 6, 7, 1.6], size=9)

H2("Problems Found and Improvements Made")
table(["What testing found", "Improvement made"], [
    ["A copied login cookie still worked after logging out (attack suite)", "Sessions are now kept on the server, "
     "so logging out ends them everywhere"],
    ["One LOINC code (vitamin E) was wrong", "Checked against the official list and corrected to 1823-4"],
    ["\u201cPrediabetes\u201d was read as diabetes", "Condition matching fixed and tested"],
    ["A medicine stopped today still counted as current", "Date rule corrected"],
    ["\u201c5,4\u201d was read as 54", "Only real thousands groups such as 7,200 are accepted"],
    ["The hospital header was too wide for a phone", "Menu moved to its own scrolling row"],
    ["Some dark-mode text was hard to read", "New text colour meets the WCAG AA contrast rule"],
], widths=[7.5, 8.5], size=9)
H2("How Well the App Meets User Needs")
P("The app was scored against the 44 MediLocker needs after each stage:")
table(["Version", "Needs met", "Partly met", "Missing"], [
    ["2.1 (health portfolio)", "5", "5", "34"],
    ["4.0 (MediLocker phase 1)", "26", "9", "9"],
    ["4.1 (safe to host)", "28", "8", "8"],
    ["4.2 (health standards)", "29", "9", "6"],
    ["5.0 (family, sharing, pilot)", "**35**", "**8**", "**1**"],
], widths=[6.5, 3, 3, 3], size=9.5)
H2("Plan for Testing With Real Users")
P("Before real patients use it, the app will be tried in one clinic for three months, after an independent security "
  "test. The pilot measures:")
table(["Measure", "Target"], [
    ["Patients who agree when a hospital asks", "60% or more"],
    ["Time from request to approval", "Under 3 minutes"],
    ["Time saved at registration and history-taking", "5 minutes or more per visit"],
    ["Repeat tests avoided", "1 in 10 visits or more"],
    ["Emergency access reviewed", "100%, none unjustified"],
    ["Patient survey: easy, in control, would use again", "4 out of 5 or better"],
], widths=[10, 6], size=9.5)

# ================================================================== 13. output screenshots
H1("Output Screenshots")
P("The following screens are from the working application, using a fictional demo patient.")
shots = [
    ("01_login.png", "Log in page"),
    ("02_today.png", "Today: the home screen with the results ring, shortcuts and what needs attention"),
    ("03_results.png", "Results: every saved result with its status"),
    ("04_history.png", "History: a chart of one test (vitamin D) over time"),
    ("05_lab_report.png", "Add a whole lab report in one go"),
    ("07_record.png", "My record: conditions, allergies and medicines"),
    ("08_checkups.png", "Check-ups: personal check-up plan and heart risk"),
    ("09_locker.png", "MediLocker: the patient’s number, QR code and hospital requests"),
    ("10_share.png", "Share with a doctor or carer"),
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
    "Acts as one centralised unit, so the person, doctors and hospital staff work from the same record.",
    "Keeps all health records in one organised, searchable place.",
    "Explains results in plain words and shows trends that paper reports hide.",
    "Saves time by reading lab report PDFs instead of typing every value.",
    "Puts the patient in control: consent, time limits and a full access log.",
    "Protects data with hashed passwords, encryption and two-step sign-in.",
    "Works on phones and computers, in light and dark mode, and partly in Hindi.",
    "Built only with free software, so it costs nothing to run for a small group.",
])
H2("Limitations")
bullets([
    "Reference ranges differ slightly between labs; the app gives general information, not a diagnosis.",
    "Scanned or photographed reports cannot be read yet (only text PDFs).",
    "Children’s results are shown without a range, because the built-in ranges are for adults.",
    "There are no SMS reminders, because SMS costs money; reminders are sent by email.",
    "Only part of the app is available in Hindi.",
    "Before real patients use it, an independent security test and a legal review would be needed.",
])

# ================================================================== 15. conclusion
H1("Conclusion")
P("MediLocker shows how a well-designed program can turn a pile of paper reports into an organised, useful and "
  "private health record. It becomes one centralised unit through which a person coordinates with their doctors "
  "and hospitals. The project met its objectives:")
numbered([
    "**Centralised care:** one locker, one number and one consent step connect the person, family, doctors and "
    "hospital staff, so diagnosis is quicker and tests are not repeated.",
    "**Organised records:** results, medicines, allergies and documents are stored in a structured MySQL database.",
    "**Meaningful results:** values are checked against the right range, with alerts, trends and guidance.",
    "**Patient control:** hospitals and doctors see only what the patient approves, and every access is recorded.",
    "**Security:** passwords are hashed, sensitive text is encrypted, and the app passed hundreds of attack checks.",
    "**User-centred design:** following the design-thinking steps (problem, users, ideas, design, data, prototype "
    "and testing) kept every feature tied to a real need.",
    "**Learning:** the project applied Python, SQL, file handling and exception handling to a real problem, and "
    "taught the importance of testing and of respecting users’ privacy.",
])

H2("Future Scope")
P("MediLocker can be developed further in several ways:")
bullets([
    "**ABDM connection:** link with the national ABHA health ID and exchange records with hospitals through ABDM.",
    "**Reading scanned reports:** use OCR and machine learning to read photos and scanned lab reports, once enough "
    "safe data is available.",
    "**Reminders:** phone notifications and SMS for medicine doses and check-ups.",
    "**More languages:** complete Hindi and add other Indian languages.",
    "**Home readings:** several blood pressure or sugar readings a day, with time and context.",
    "**A clinic pilot:** try the hospital portal in a real clinic and measure how many repeat tests are avoided.",
])

# ================================================================== 16. bibliography
H1("Bibliography / References")
numbered([
    "MediLocker source code and README \u2013 " + GITHUB,
    "CBSE Class XII Computer Science (083) Syllabus, " + YEAR + ".",
    "Sumita Arora – Computer Science with Python, Class XII, Dhanpat Rai & Co.",
    "Python documentation – https://docs.python.org/3/",
    "Flask documentation – https://flask.palletsprojects.com/",
    "MySQL 8.0 Reference Manual – https://dev.mysql.com/doc/",
    "Ayushman Bharat Digital Mission (ABDM) – https://abdm.gov.in/",
    "Digital Personal Data Protection Act, 2023, and Rules, 2025 – Government of India.",
    "HL7 FHIR R4 specification – https://hl7.org/fhir/R4/",
    "LOINC (Logical Observation Identifiers Names and Codes) – https://loinc.org/",
    "World Health Organization \u2013 Noncommunicable diseases fact sheet, 2025, and Global report on hypertension, 2025.",
    "International Diabetes Federation \u2013 IDF Diabetes Atlas, 11th edition, 2025.",
    "D\u2019Agostino R.B. et al. \u2013 General cardiovascular risk profile for use in primary care: the Framingham "
    "Heart Study. Circulation, 2008.",
    "Inker L.A. et al. \u2013 New creatinine- and cystatin C-based equations to estimate GFR without race. New "
    "England Journal of Medicine, 2021.",
    "IBM EdTech Youth Challenge \u2013 AI Project Logbook (design-thinking stages).",
])

doc.save(OUT)
print("saved", OUT)
