"""Builds the MediLocker source code listing as a Word file, in the same style as the project report.

Every Python and SQL file of the app is printed, grouped by what it does. config.py is left out because it holds
the real database password and keys; the demo password and demo authenticator secret are masked.

    python dev/build_source_code.py <output .docx>

Then dev/finish_project_report.ps1 <output .docx> fills in the index and saves the PDF.
"""
import ast
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from code_trim import trim  # noqa: E402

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
TITLE = "MEDILOCKER: A PERSONAL HEALTH RECORD AND MEDICAL LOCKER"
STUDENTS = [("S. Yaswanth Reddy", "27"), ("V. Chandrahas Varma", "32")]
CLASS_SECTION = "XII - B"

# what is printed, in reading order: (chapter, intro, [files])
GROUPS = [
    ("Main Application", "The Flask web application: every page, form and route of MediLocker.", ["app.py"]),
    ("Health Logic", "The rules that check results, plan check-ups, read lab reports and label data with "
     "standard codes. None of these files needs Flask or the database, so each can be unit-tested on its own.",
     ["logic.py", "report_reader.py", "reminders.py", "standards.py"]),
    ("Locker and Sharing", "The locker number, hospital access with the patient's approval, share "
     "links, family profiles and the document vault.",
     ["medilocker.py", "locker_logic.py", "sharing.py", "family.py", "documents.py"]),
    ("Security and Privacy", "Encryption of sensitive text, two-step sign-in, the DPDP Act privacy rules, "
     "grievances and anonymised statistics.",
     ["fieldcrypt.py", "twofactor.py", "privacy.py", "grievances.py", "public_stats.py"]),
    ("Data Exchange", "Moving data in and out: FHIR R4 records and phone health app files.",
     ["fhir_export.py", "health_import.py", "phone_import.py"]),
    ("Support Modules", "Database connection, email, hosted settings and the web server entry point.",
     ["db.py", "mailer.py", "config_env.py", "wsgi.py"]),
    ("Administration Tools", "Small programs run by the person who operates MediLocker.",
     ["add_hospital.py", "reset_password.py", "encrypt_data.py", "purge_old_logs.py", "send_reminders.py",
      "seed_demo.py", "sqlite_demo.py", "pythonanywhere_setup.py"]),
    ("Database Scripts", "The SQL scripts: the full schema, the reference data and the upgrades between versions.",
     [os.path.join("sql", f) for f in sorted(os.listdir(os.path.join(APP, "sql"))) if f.endswith(".sql")]),
    ("Patient Pages", "The HTML templates (Jinja) for everything a patient or guardian sees. base.html gives every "
     "page the same layout and menus; the other pages fill in its content block.",
     None),
    ("Hospital Pages", "The HTML templates for the hospital portal used by doctors, nurses and the front desk.", None),
    ("Unit Tests", "The automatic tests for the parts of MediLocker that need no web server or database. "
     "Run them with:  python -m unittest discover -s tests", ["tests/" + f for f in sorted(os.listdir(
         os.path.join(APP, "tests"))) if f.endswith(".py")]),
    ("Settings Files", "The small files that tell a computer or a hosting service how to run MediLocker.",
     ["requirements.txt", ".python-version", "Procfile", ".do/app.yaml"]),
    ("Style and Scripts", "The style sheet (CSS) that gives the app its look in light and dark mode, and the "
     "JavaScript that makes forms quicker to use and lets the app work like an installed phone app.", None),
]

# one word and a one-line description for each web file (keyed by its path inside HealthPortfolio)
WEB = {
    "templates/base.html": ("Layout", "The frame of every patient page: menus, sidebar, tab bar and messages."),
    "templates/_macros.html": ("Components", "Small reusable pieces such as status badges and icons."),
    "templates/_result_form_fields.html": ("Fields", "The value, unit and date boxes shared by the result forms."),
    "templates/alerts.html": ("Alerts", "Open and resolved alerts for results outside the range."),
    "templates/checkups.html": ("Screening", "The personal check-up plan and the heart risk score."),
    "templates/claim.html": ("Handover", "A young person takes over their own profile at 18."),
    "templates/dashboard.html": ("Dashboard", "Today: the results ring, quick actions and what needs attention."),
    "templates/documents.html": ("Vault", "Upload and list encrypted documents such as prescriptions and scans."),
    "templates/error.html": ("Errors", "The friendly page shown when something goes wrong."),
    "templates/family.html": ("Household", "Children's and family members' profiles managed from one login."),
    "templates/forgot_password.html": ("Reset", "Set a new password with the recovery code."),
    "templates/guidance.html": ("Guidance", "Food and lifestyle advice for each out-of-range result."),
    "templates/health_data.html": ("Results", "Add one result and see every saved result with its status."),
    "templates/health_edit.html": ("Editing", "Change a saved result."),
    "templates/history.html": ("History", "A chart of one test over time, with medicine changes."),
    "templates/import_report.html": ("Upload", "Read a lab report PDF and check the values before saving."),
    "templates/lab_report.html": ("Report", "The full lab report form: every test on one page."),
    "templates/leaflet.html": ("Leaflet", "A printable leaflet that explains MediLocker to patients."),
    "templates/lifestyle.html": ("Lifestyle", "The daily log of sleep, exercise, water, steps and weight."),
    "templates/login.html": ("Login", "The patient sign-in page."),
    "templates/login_code.html": ("Passcode", "The second step of sign-in: the code from the authenticator app."),
    "templates/medicine_chart.html": ("Doses", "The medicine chart and today's doses to tick off."),
    "templates/more.html": ("Menu", "The phone's More page: everything not on the tab bar."),
    "templates/notice.html": ("Notice", "The privacy notice a new user agrees to."),
    "templates/notice_update.html": ("Consent", "Agree again when the privacy notice changes."),
    "templates/offline.html": ("Offline", "Shown by the installed app when there is no connection."),
    "templates/phone_import.html": ("Syncing", "Import steps, weight, sleep and blood pressure from a phone app."),
    "templates/privacy.html": ("Policy", "The full privacy notice."),
    "templates/profile.html": ("Profile", "Personal details, password, email and account settings."),
    "templates/record.html": ("Record", "Conditions, allergies and medicines."),
    "templates/recovery_code.html": ("Backup", "Shows the recovery code once, to save safely."),
    "templates/register.html": ("Registration", "Create a new account."),
    "templates/rights.html": ("Rights", "Data rights: get a copy, correct, delete, withdraw consent, complain."),
    "templates/share.html": ("Links", "Make and manage time-limited share links for a doctor or carer."),
    "templates/share_pin.html": ("PIN", "Asks for the PIN before a protected share link opens."),
    "templates/share_view.html": ("Viewer", "What the doctor or carer sees through a share link."),
    "templates/two_step.html": ("Authenticator", "Turn two-step sign-in on or off with a QR code."),
    "templates/locker/locker.html": ("Approvals", "The MediLocker page: number, hospital requests and the access log."),
    "templates/locker/card.html": ("Card", "The printable MediLocker card with QR code and emergency details."),
    "templates/hospital/hospital_base.html": ("Portal", "The frame of every hospital page: menu and staff details."),
    "templates/hospital/login.html": ("Access", "Staff sign-in with the Hospital Code."),
    "templates/hospital/home.html": ("Desk", "The staff home page: open requests and patients in care."),
    "templates/hospital/find.html": ("Search", "Find a patient by MediLocker number (only a hint before approval)."),
    "templates/hospital/request.html": ("Request", "Ask the patient for chosen sections for a set time."),
    "templates/hospital/patient.html": ("Patient", "The approved view of a patient's record, and the visit note form."),
    "templates/hospital/emergency.html": ("Emergency", "Break-glass access to the emergency summary, with a reason."),
    "templates/hospital/reviews.html": ("Reviews", "The administrator's review of every emergency access."),
    "templates/hospital/staff.html": ("Staff", "The administrator adds and manages staff accounts."),
    "templates/hospital/pilot.html": ("Pilot", "Pilot measures: approvals, timings and repeat tests avoided."),
    "templates/hospital/password.html": ("Password", "Staff change their own password."),
    "templates/hospital/terms.html": ("Terms", "The terms staff accept before using the portal."),
    "static/css/style.css": ("Styling", "The whole look of the app: colours, layout, light and dark mode."),
    "static/js/app.js": ("Interaction", "Live range checks, confirmations, unsaved-change warnings and more."),
    "tests/test_fieldcrypt.py": ("Confidentiality", "Tests that sensitive text is encrypted and decrypted correctly."),
    "tests/test_locker_logic.py": ("Lockers", "Tests MediLocker numbers, check digits, codes and signed visit records."),
    "tests/test_logic.py": ("Accuracy", "Tests ranges, statuses, alerts, check-ups, heart risk and input checks."),
    "tests/test_privacy.py": ("Compliance", "Tests the DPDP Act rules: consent, notices, data rights."),
    "tests/test_reminders.py": ("Scheduling", "Tests when reminder emails are due and what they say."),
    "tests/test_report_reader.py": ("Parsing", "Tests reading values, units and dates from lab report text."),
    "tests/test_standards.py": ("Terminology", "Tests LOINC and ICD-10 codes, ABHA numbers and addresses."),
    "tests/test_twofactor.py": ("Tokens", "Tests the six-digit codes of two-step sign-in."),
    "tests/test_v5.py": ("Regression", "Tests the version 5.0 parts: phone imports, units, trends, statistics."),
    "requirements.txt": ("Dependencies", "The Python libraries MediLocker needs, installed with pip."),
    ".python-version": ("Runtime", "The Python version the hosting service should use."),
    "Procfile": ("Process", "How a hosting service starts the web server."),
    ".do/app.yaml": ("Hosting", "The app and database layout for DigitalOcean App Platform (no secrets)."),
    "static/js/sw.js": ("Caching", "The service worker: shows the offline page; never stores health pages."),
}
_tpl = os.path.join(APP, "templates")
_found = sorted(os.path.relpath(os.path.join(d, f), APP).replace(os.sep, "/")
                for d, _, fs in os.walk(_tpl) for f in fs if f.endswith(".html"))
_found += ["static/css/style.css", "static/js/app.js", "static/js/sw.js"]
_found += ["tests/" + f for f in os.listdir(os.path.join(APP, "tests")) if f.endswith(".py")]
_found += ["requirements.txt", ".python-version", "Procfile", ".do/app.yaml"]
assert set(_found) == set(WEB), f"web files without a heading: {sorted(set(_found) ^ set(WEB))}"
_web = {"Patient Pages": [k for k in WEB if k.startswith("templates/") and not k.startswith("templates/hospital/")],
        "Hospital Pages": [k for k in WEB if k.startswith("templates/hospital/")],
        "Style and Scripts": [k for k in WEB if k.startswith("static/")]}
GROUPS = [g[:2] + (_web[g[0]],) if g[0] in _web else g for g in GROUPS]
_order = ["Unit Tests", "Settings Files"]      # these two come last
GROUPS = [g for g in GROUPS if g[0] not in _order] + [g for name in _order for g in GROUPS if g[0] == name]
# one word for what each file does: used as its heading in the index
WORDS = {
    "app.py": "Website",
    "logic.py": "Calculations", "report_reader.py": "Reading", "reminders.py": "Reminders",
    "standards.py": "Standards",
    "medilocker.py": "Locker", "locker_logic.py": "Verification", "sharing.py": "Sharing", "family.py": "Family",
    "documents.py": "Documents",
    "fieldcrypt.py": "Encryption", "twofactor.py": "Authentication", "privacy.py": "Privacy",
    "grievances.py": "Grievances", "public_stats.py": "Statistics",
    "fhir_export.py": "Exchange", "health_import.py": "Importing", "phone_import.py": "Medication",
    "db.py": "Database", "mailer.py": "Email", "config_env.py": "Settings",
    "wsgi.py": "Server",
    "add_hospital.py": "Onboarding", "reset_password.py": "Recovery", "encrypt_data.py": "Securing",
    "purge_old_logs.py": "Cleanup", "send_reminders.py": "Mailing", "seed_demo.py": "Samples",
    "sqlite_demo.py": "Demonstration", "pythonanywhere_setup.py": "Deployment",
    "01_schema.sql": "Schema", "02_reference_data.sql": "Ranges", "03_upgrade_existing.sql": "Migration",
    "04_upgrade_v3.sql": "Checkups", "05_upgrade_v3_2.sql": "Notifications", "06_upgrade_medilocker.sql": "Hospitals",
    "07_upgrade_safe_hosting.sql": "Hardening", "08_upgrade_standards.sql": "Coding", "09_upgrade_v5.sql": "Families",
}
_all_words = list(WORDS.values()) + [w for w, _ in WEB.values()]
assert len(set(_all_words)) == len(_all_words), "every heading word must be different"


def word(f):
    return WEB[f][0] if f in WEB else WORDS[os.path.basename(f)]


def shown_name(f):
    if f in WEB:
        return f.split("/", 1)[1] if f.startswith(("templates/", "static/")) else f
    return os.path.basename(f)

MASK = [  # values that are fine in a demo but have no place in a printed listing
    (re.compile(r'^(DEMO_PASSWORD = )"[^"]*"', re.M), r'\1"********"'),
    (re.compile(r'^(DEMO_TOTP_SECRET = )"[^"]*"', re.M), r'\1"********"'),
    (re.compile(r'Demo1234'), '********'),
    (re.compile(r'DEMOCITY(DEMOCITY)+'), '********'),
]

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

code = doc.styles.add_style("Code", WD_STYLE_TYPE.PARAGRAPH)
code.font.name, code.font.size, code.font.color.rgb = MONO, Pt(7.5), INK
set_font(code, MONO)
code.paragraph_format.space_after = Pt(0)
code.paragraph_format.space_before = Pt(0)
code.paragraph_format.line_spacing = 1.0
code.paragraph_format.left_indent = Cm(0.9)
code.paragraph_format.first_line_indent = Cm(-0.9)
code.paragraph_format.widow_control = False


tbl_style = doc.styles.add_style("Table text", WD_STYLE_TYPE.PARAGRAPH)
tbl_style.font.size = Pt(8.5)
tbl_style.font.name = FONT
set_font(tbl_style, FONT)
tbl_style.paragraph_format.space_after = Pt(0)
tbl_style.paragraph_format.space_before = Pt(0)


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


def light_table(header, rows, widths, size=9.5, spacing=1.1):
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    b = OxmlElement("w:tblBorders")
    for side, spec in (("top", (8, "7A7A80")), ("bottom", (8, "7A7A80")), ("insideH", (4, "D9D9DE")),
                       ("left", None), ("right", None), ("insideV", None)):
        e = OxmlElement(f"w:{side}")
        if spec:
            for k, v in (("val", "single"), ("sz", str(spec[0])), ("space", "0"), ("color", spec[1])):
                e.set(qn(f"w:{k}"), v)
        else:
            e.set(qn("w:val"), "nil")
        b.append(e)
    t._tbl.tblPr.append(b)
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        rr = c.paragraphs[0].add_run(h)
        rr.font.size, rr.font.color.rgb = Pt(size), BLUE
        c.paragraphs[0].paragraph_format.space_after = Pt(0)
        tb = OxmlElement("w:tcBorders")
        e = OxmlElement("w:bottom")
        for k, v in (("val", "single"), ("sz", "8"), ("space", "0"), ("color", "7A7A80")):
            e.set(qn(f"w:{k}"), v)
        tb.append(e)
        c._tc.get_or_add_tcPr().append(tb)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            para = cells[i].paragraphs[0]
            para.style = tbl_style
            para.add_run(v).font.size = Pt(size)
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = spacing
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    gap()


def side_heading(text):
    """Looks like a sub-heading but stays out of the index."""
    p = P(text, "left", size=13, color=BLUE)
    p.runs[0].bold = True
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    return p


def describe(path):
    text = open(path, encoding="utf-8").read()
    if path.endswith(".py"):
        d = ast.get_docstring(ast.parse(text)) or ""
        first = " ".join(d.split("\n\n")[0].split())
    else:
        lines = [ln[2:].strip() for ln in text.splitlines()[:8] if ln.startswith("--") and not set(ln) <= {"-", "="}]
        first = " ".join(lines).split(" : ", 1)[-1]
    first = re.split(r"(?<=\.)\s", first, maxsplit=1)[0]
    return first[:1].upper() + first[1:]


FULL = True   # True: every line exactly as written. False: only the important comments (dev/code_trim.py)


def read_code(path):
    text = open(path, encoding="utf-8").read().expandtabs(4)
    return text if FULL else trim(path, text)


def listing(path):
    text = read_code(path)
    for rx, rep in MASK:
        text = rx.sub(rep, text)
    lines = text.rstrip("\n").split("\n")
    width = len(str(len(lines)))
    for n, line in enumerate(lines, 1):
        p = doc.add_paragraph(style="Code")
        num = p.add_run(f"{n:>{width}}  ")
        num.font.color.rgb = RGBColor(0xA0, 0xA0, 0xA8)
        if line:
            p.add_run(line)
    return len(lines)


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

# ================================================================== index
p = doc.add_paragraph()
p.add_run().add_break(WD_BREAK.PAGE)
p = P("INDEX", "left", size=22)
p.runs[0].underline = True
add_field(doc.add_paragraph().add_run(), 'TOC \\o "1-2" \\h \\z \\u')

# ================================================================== about this listing
all_files = [f for _, _, files in GROUPS for f in files]
present = {f for f in os.listdir(APP) if f.endswith(".py")} | {os.path.join("sql", f) for f in os.listdir(
    os.path.join(APP, "sql")) if f.endswith(".sql")}
missing = sorted(present - set(all_files) - {"config.py"})
assert not missing, f"files not placed in a group: {missing}"
counts = {f: read_code(os.path.join(APP, f)).rstrip("\n").count("\n") + 1 for f in all_files}

doc.add_heading("About This Listing", level=1)
def _lines(ext):
    return sum(n for f, n in counts.items() if f.endswith(ext))


P(f"This document contains the complete source code of MediLocker: **{len(all_files)} files** and about "
  f"**{round(sum(counts.values()), -2):,} lines**, printed exactly as written, with every comment:")
for lang, use, ext in (("Python (Flask)", "the program, its tools and its unit tests", ".py"),
                       ("SQL (MySQL)", "the database tables and reference data", ".sql"),
                       ("HTML (Jinja templates)", "the layout of every page", ".html"),
                       ("CSS", "the look: colours, layout, light and dark mode", ".css"),
                       ("JavaScript", "quicker forms and the installable phone app", ".js"),
                       ("Settings files", "libraries to install and how a server starts the app", None)):
    bp = doc.add_paragraph(style="List Bullet")
    bp.paragraph_format.space_after = Pt(2)
    n = _lines(ext) if ext else sum(v for f, v in counts.items() if not f.endswith((".py", ".sql", ".html",
                                                                                         ".css", ".js")))
    runs(bp, f"**{lang}**: {use} (about {round(n, -1) if n > 20 else n:,} lines)")
P("The same code is on GitHub: **https://github.com/Sanivarapu-Yaswanth-Reddy/MediLocker**")
P("The files are grouped by what they do, and numbered the same way as in the index. Each file is listed by one word "
  "for what it does (for example, 2.1 Calculations); the line under it gives the file name, a one-line "
  "description and its number of lines. Every line of code is numbered so that it can be referred to during the viva.")

side_heading("Left Out on Purpose")
P("**config.py** holds the real database password, the secret key and the encryption keys, so it is never "
  "printed or shared. A safe copy of the settings it contains is shown in **config_env.py**, which reads them "
  "from the server's environment instead. The demo password and the demo authenticator secret are replaced by "
  "a row of stars wherever they appear. The app's icons are pictures, not code, so they are not printed. The "
  "developer tools in the dev folder (test suites and the scripts that build these documents) are on GitHub.")
# ================================================================== the code
for g, (chapter, intro, files) in enumerate(GROUPS, 1):
    doc.add_heading(f"{g}. {chapter}", level=1)
    P(intro)
    for i, f in enumerate(files):
        h = doc.add_heading(f"{g}.{i + 1}  {word(f)}", level=2)
        if i == 0:
            h.paragraph_format.space_before = Pt(6)
        about = WEB[f][1] if f in WEB else describe(os.path.join(APP, f))
        d = P(f"**{shown_name(f)}**  \u2013  " + about + f"  ({counts[f]:,} lines)",
              "left", size=9.5, color=GREY, italic=True)
        d.paragraph_format.keep_with_next = True
        d.paragraph_format.space_after = Pt(4)
        listing(os.path.join(APP, f))

doc.save(OUT)
print("saved", OUT, "files:", len(all_files), "lines:", sum(counts.values()))
