"""Builds the Health Portfolio source code listing as a Word file, in the same style as the project report.

The code is printed compactly and continuously, with a folder tree as index, by dev/code_listing.py. config.py is left out
because it holds the real database password and keys; demo passwords are masked.

    python dev/build_source_code.py <output .docx>

Then dev/finish_project_report.ps1 <output .docx> fills in the index and saves the PDF.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import code_listing as CL  # noqa: E402

OUT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "HealthPortfolio")
LOGO = os.path.join(HERE, "report_assets", "dps_logo.png")

RED = RGBColor(0xC0, 0x00, 0x00)
BLUE = RGBColor(0x1F, 0x6F, 0xC1)
GREEN = RGBColor(0x0B, 0x73, 0x6B)
INK = RGBColor(0x1E, 0x1E, 0x22)
GREY = RGBColor(0x59, 0x59, 0x60)
FONT, MONO = "Arial", "Consolas"
YEAR = "2026-27"
TITLE = "HEALTH PORTFOLIO: A PERSONAL HEALTH RECORD FOR FAMILIES AND DOCTORS"
STUDENTS = [("S. Yaswanth Reddy", "27"), ("V. Chandrahas Varma", "32")]
CLASS_SECTION = "XII - B"

doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
sec.top_margin = sec.bottom_margin = Cm(2.3)
sec.left_margin = sec.right_margin = Cm(2.3)
sec.footer_distance = Cm(1.2)


def page_border(section):
    b = OxmlElement("w:pgBorders")
    b.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        for k, v in (("val", "single"), ("sz", "12"), ("space", "24"), ("color", "000000")):
            e.set(qn(f"w:{k}"), v)
        b.append(e)
    section._sectPr.append(b)


def add_field(run, code):
    for kind, text in (("begin", None), ("instr", code), ("separate", None), ("text", "1"), ("end", None)):
        if kind in ("begin", "separate", "end"):
            f = OxmlElement("w:fldChar")
            f.set(qn("w:fldCharType"), kind)
            run._r.append(f)
        else:
            t = OxmlElement("w:instrText" if kind == "instr" else "w:t")
            t.set(qn("xml:space"), "preserve")
            t.text = text
            run._r.append(t)


page_border(sec)
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = fp.add_run()
r.font.name, r.font.size = FONT, Pt(10)
add_field(r, "PAGE")

st = doc.styles["Normal"]
st.font.name, st.font.size, st.font.color.rgb = FONT, Pt(11), INK
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.2


def set_font(style, name):
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(a), name)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if fonts.get(qn(a)) is not None:
            del fonts.attrib[qn(a)]


for name, size, color in (("Heading 1", 20, RED), ("Heading 2", 13, BLUE)):
    h = doc.styles[name]
    h.font.name, h.font.size, h.font.bold, h.font.color.rgb, h.font.italic = FONT, Pt(size), True, color, False
    set_font(h, FONT)
    h.paragraph_format.space_before = Pt(0 if name == "Heading 1" else 16)
    h.paragraph_format.space_after = Pt(8 if name == "Heading 1" else 2)
    h.paragraph_format.keep_with_next = True
doc.styles["Heading 1"].paragraph_format.page_break_before = True

CL.add_styles(doc)


def runs(p, text, size=None, color=None, italic=False):
    for i, part in enumerate(re.split(r"\*\*", text)):
        if part:
            r = p.add_run(part)
            r.bold, r.italic = i % 2 == 1, italic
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


def gap(n=1):
    for _ in range(n):
        doc.add_paragraph().paragraph_format.space_after = Pt(0)


# ================================================================== cover
gap(2)
P("COMPUTER SCIENCE INVESTIGATORY PROJECT", "center", size=20, color=RED).runs[0].bold = True
gap(1)
P("TITLE: **" + TITLE + "**", "center", size=12.5)
gap(1)
P("SOURCE CODE", "center", size=18, color=BLUE).runs[0].bold = True
gap(1)
p = P("**ACADEMIC YEAR**", "center", size=12)
p.paragraph_format.space_after = Pt(0)
P("**" + YEAR + "**", "center", size=12)
gap(1)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(LOGO, width=Cm(3.4))
gap(1)
P("DELHI PUBLIC SCHOOL", "center", size=16, color=GREEN).runs[0].bold = True
P("**NACHARAM, SECUNDERABAD**", "center", size=10.5)
gap(2)
p = P("SUBMITTED BY", "center", size=10, italic=True)
p.paragraph_format.space_after = Pt(2)
t = doc.add_table(rows=3, cols=2)
t.style = "Table Grid"
t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, (lab, values) in enumerate((("NAMES OF THE STUDENTS", [n for n, _ in STUDENTS]),
                                   ("CLASS / SECTION", [CLASS_SECTION]),
                                   ("ROLL NO.", [r for _, r in STUDENTS]))):
    left, right = t.rows[i].cells
    rr = left.paragraphs[0].add_run(lab)
    rr.bold, rr.font.size = True, Pt(9.5)
    for k, v in enumerate(values):
        para = right.paragraphs[0] if k == 0 else right.add_paragraph()
        para.paragraph_format.space_after = Pt(0)
        para.add_run(v).font.size = Pt(10.5)
    left.width, right.width = Cm(5.5), Cm(8.5)
    t.rows[i].height = Cm(0.9)

# ================================================================== about and index
tree = CL.load()
n_files, n_lines = CL.stats(tree)
p = doc.add_paragraph()
p.add_run().add_break(WD_BREAK.PAGE)
P("ABOUT THIS CODE", "left", size=16, color=RED).runs[0].bold = True
for text in CL.about(n_files, n_lines):
    P(text)
P("The same code is on GitHub: https://github.com/Sanivarapu-Yaswanth-Reddy/HealthPortfolioApp_", "left")
P("INDEX", "left", size=16, color=RED).runs[0].bold = True
CL.print_index(doc, add_field, tree)

# ================================================================== the code
CL.print_code(doc, tree)

doc.save(OUT)
print("saved", OUT, "files:", n_files, "lines:", sum(n_lines.values()))
