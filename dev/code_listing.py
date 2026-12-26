"""The printed source code. The index is a tree: main folder -> language -> feature -> file. The code itself is
printed language by language, every file whole and continuous, with a small separator where a file or a feature starts.

STRUCTURE says which files belong to which feature. app.py and the database schema serve every feature, so their
statements are labelled with the feature they work for, and the index points to each of those places.
load() checks that every file, and every statement of the two shared files, is there exactly once.

Used by build_source_code.py (code on its own) and build_project_report.py (the merged project file).
"""
import ast
import os
import re

from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from code_compact import compact, compact_python, pack, sql_statements

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "HealthPortfolio")
CORE, DATABASE = "App Core", "Database"
MAIN = "Health Portfolio"
LANGUAGES = ("Python", "HTML", "CSS", "JavaScript", "SQL", "Settings")

# folder: (what it is, whole files, parts of app.py, tables from the schema)
STRUCTURE = {
    CORE: ("What every page shares: the frame, the style, start-up, the health rules and encryption.",
           "templates/base.html templates/_macros.html templates/error.html templates/offline.html "
           "static/css/style.css static/js/app.js static/js/sw.js db.py config_env.py wsgi.py logic.py fieldcrypt.py",
           "", ""),
    "Register": ("Making an account and getting the recovery code.",
                 "templates/register.html templates/recovery_code.html",
                 "register recovery_code_page latest_adult_dob new_recovery_code normalise_code show_recovery_code",
                 "users"),
    "Login": ("Signing in, the second step, lock-out and signing out.",
              "templates/login.html templates/login_code.html",
              "login DEVICE_COOKIE DEVICE_DAYS finish_login login_code logout locked_message record_failed_attempt "
              "new_server_session server_session_ok end_server_session start_session unlock RATE_LIMITS ip_hash "
              "rate_limited note_rate", "rate_events user_devices user_sessions"),
    "Forgot Password": ("Setting a new password with the recovery code.", "templates/forgot_password.html",
                        "RESET_MINUTES reset_ticket forgot_password ticket_alive", ""),
    "Today": ("The home page: what needs attention and what is coming up.", "templates/dashboard.html",
              "dashboard greeting_for RING_LENGTH in_range_ring", ""),
    "Results": ("Adding, changing and listing test results.",
                "templates/health_data.html templates/health_edit.html templates/_result_form_fields.html",
                "health_data edit_health_record delete_health_record back_to_same_page read_result_form confirm_key "
                "save_result store_result tests_grouped plural join_remarks day_error",
                "test_categories test_types reference_ranges health_records"),
    "Lab Report": ("Typing in a whole report, or reading it from a PDF or FHIR file.",
                   "templates/lab_report.html templates/import_report.html report_reader.py",
                   "bulk_confirm_key lab_report render_lab_report import_fhir show_imported import_report", ""),
    "History": ("One test over time.", "templates/history.html", "history_page", ""),
    "Lifestyle": ("Sleep, steps, weight and more, by hand or from a phone app.",
                  "templates/lifestyle.html templates/phone_import.html phone_import.py health_import.py",
                  "LIFESTYLE_COLUMNS lifestyle_summary record_weight lifestyle_page delete_lifestyle",
                  "lifestyle_records"),
    "Check-ups": ("Doctor visits and suggested check-ups.", "templates/checkups.html",
                  "doctor_visits upcoming_visits checkups_page", "doctor_visits"),
    "Guidance": ("Advice for results outside the range.", "templates/guidance.html", "guidance_page", "guidance"),
    "Alerts": ("Results that need a look.", "templates/alerts.html",
               "alert_fields refresh_test_alerts refresh_all_alerts alerts_page resolve_alert resolve_all_alerts",
               "health_alerts"),
    "My Record": ("Conditions, allergies and medicines.", "templates/record.html",
                  "SEVERITY_ORDER allergies_of active_conditions current_medications read_optional_date RECORD_TABLES "
                  "record_page", "conditions allergies medications"),
    "Documents": ("Prescriptions, scans and summaries, stored encrypted.", "templates/documents.html documents.py",
                  "", "documents"),
    "Share With a Doctor": ("The link that opens the doctor's report.",
                            "templates/share.html templates/share_pin.html templates/share_view.html "
                            "templates/_report_sections.html sharing.py", "", "share_links share_views"),
    "Family": ("Linked accounts and children's profiles.",
               "templates/family.html templates/family_view.html templates/claim.html family.py", "", "family_links"),
    "Profile": ("Personal details, password, email and reminders.",
                "templates/profile.html mailer.py reminders.py send_reminders.py",
                "profile VERIFY_DAYS RESEND_MINUTES verify_serializer stop_token send_verification "
                "save_email_settings _save_email_settings verify_email stop_reminders send_mail erase_account", ""),
    "Two-Step Sign-in": ("Codes from an authenticator app.", "templates/two_step.html twofactor.py",
                         "TWO_STEP_TABLES TICKET_MINUTES LOGIN_CODE_MINUTES qr_svg second_step_row login_code_hash "
                         "check_second_step start_ticket read_ticket mask_email two_step_action two_step_page_data "
                         "two_step", ""),
    "Privacy and Data Rights": ("Consent, the privacy notice, copies of the data and complaints.",
                                "templates/privacy.html templates/notice.html templates/notice_update.html "
                                "templates/rights.html privacy.py grievances.py fhir_export.py standards.py",
                                "record_consent privacy_notice notice_update rights_page export_everything export_fhir",
                                "consent_records grievances"),
    "More": ("The phone menu.", "templates/more.html", "more_page", ""),
    DATABASE: ("The rest of the database scripts: creating it, the reference data and the upgrade.",
               "sql/02_reference_data.sql sql/03_upgrade_v6.sql sqlite_demo.py", "", ""),
    "Admin Tools": ("Small programs for the person who runs the app.",
                    "reset_password.py encrypt_data.py purge_old_logs.py public_stats.py seed_demo.py "
                    "pythonanywhere_setup.py", "", ""),
    "Tests": ("The automatic unit tests.", "tests/*", "", ""),
    "Hosting": ("How a server installs and starts the app.",
                "requirements.txt .python-version Procfile .do/app.yaml", "", ""),
}

MASK = [  # demo values that have no place in print
    (re.compile(r'^(DEMO_PASSWORD = )"[^"]*"', re.M), r'\1"********"'),
    (re.compile(r'^(DEMO_TOTP_SECRET = )"[^"]*"', re.M), r'\1"********"'),
    (re.compile(r"Demo1234"), "********"),
    (re.compile(r"DEMOCITY(DEMOCITY)+"), "********"),
]


def language(path):
    return {".html": "HTML", ".css": "CSS", ".js": "JavaScript", ".py": "Python", ".sql": "SQL"}.get(
        os.path.splitext(path)[1], "Settings")


def _read(path):
    return open(os.path.join(APP, path), encoding="utf-8").read()


def _on_disk():
    files = [f for f in os.listdir(APP) if f.endswith(".py") and f != "config.py"]
    for d in ("templates", "static/css", "static/js", "sql", "tests"):
        files += [f"{d}/{f}" for f in sorted(os.listdir(os.path.join(APP, d)))
                  if f.endswith((".html", ".css", ".js", ".sql", ".py"))]
    return files + ["requirements.txt", ".python-version", "Procfile", ".do/app.yaml"]


def _app_runs():
    """app.py as [(feature, code)], feature by feature. App Core comes first; its last lines, which plug in the
    other modules and start the server, stay last, because everything else must exist by then."""
    src = compact_python(_read("app.py"))
    lines = src.rstrip("\n").split("\n")
    owner = {}
    for feature, (_, _, names, _) in STRUCTURE.items():
        for n in names.split():
            assert n not in owner, f"{n} is in two features"
            owner[n] = feature
    runs, used, at = [], set(), 0
    for node in ast.parse(src).body:
        name = getattr(node, "name", None)
        if name is None and isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        assert start == at + 1, f"app.py line {at + 1} is not printed"
        at = node.end_lineno
        used.add(name)
        feature = owner.get(name, CORE)
        if not runs or runs[-1][0] != feature:
            runs.append((feature, []))
        runs[-1][1].extend(lines[start - 1:at])
    assert at == len(lines) and not set(owner) - used, sorted(set(owner) - used)
    assert runs[-1][0] == CORE
    end = runs.pop()
    grouped = [(f, [ln for g, c in runs if g == f for ln in c]) for f in STRUCTURE]
    grouped = [(f, c) for f, c in grouped if c] + [end]
    assert sorted(ln for _, c in grouped for ln in c) == sorted(lines), "a line of app.py was lost"
    return [(f, "\n".join(c) + "\n") for f, c in grouped]


def _schema_runs():
    owner = {t: f for f, (_, _, _, tables) in STRUCTURE.items() for t in tables.split()}
    runs, seen = [], set()
    for st in sql_statements(_read("sql/01_schema.sql")):
        m = re.match(r"CREATE TABLE IF NOT EXISTS (\w+)", st[0])
        if m:
            seen.add(m.group(1))
        feature = owner[m.group(1)] if m else DATABASE
        if not runs or runs[-1][0] != feature:
            runs.append((feature, []))
        runs[-1][1].append(pack(st))
    assert seen == set(owner), sorted(set(owner) - seen)
    return [(f, "\n".join(c) + "\n") for f, c in runs]


def load():
    """[(language, [(file, [(feature, code)])])] in printing order, checked to be complete."""
    files = [("app.py", _app_runs()), ("sql/01_schema.sql", _schema_runs())]
    for feature, (_, names, _, _) in STRUCTURE.items():
        names = [f for f in _on_disk() if f.startswith("tests/")] if names == "tests/*" else names.split()
        files += [(f, [(feature, compact(f, _read(f)))]) for f in names]
    assert sorted(f for f, _ in files) == sorted(_on_disk()), {f for f, _ in files} ^ set(_on_disk())
    for rx, rep in MASK:
        files = [(f, [(k, rx.sub(rep, c)) for k, c in runs]) for f, runs in files]
    return [(la, [x for x in files if language(x[0]) == la]) for la in LANGUAGES]


def stats(tree):
    """(files on disk, {language: printed lines})."""
    return len(_on_disk()), {la: sum(c.count("\n") for _, runs in files for _, c in runs) for la, files in tree}


def about(n_files, lines):
    """The opening paragraphs of the listing."""
    langs = ", ".join(f"{la} {n:,}" for la, n in sorted(lines.items(), key=lambda x: -x[1]))
    return [
        f"This is the complete code of Health Portfolio: **{n_files} files**, printed as {sum(lines.values()):,} "
        f"numbered lines ({langs}).",
        "The index is a folder tree. Inside the main folder there is one folder for each language, and inside each "
        "language there is a folder for each feature of the app, with the files that make it work. Code that every "
        "feature needs is under App Core.",
        "The tree is only for finding things. The code itself is printed without a break, language by language and "
        "file by file, with a thin line and a small label where a new file or feature begins. app.py and "
        "01_schema.sql serve many features, so they appear in many folders of the index.",
        "app.py is printed feature by feature, so that everything about logging in, for example, can be read in one "
        "place. In the file on the computer the same functions stand in a slightly different order.",
        "Function names are in bold, and functions that had a description keep its first sentence. Other comments and "
        "blank lines are left out to save paper, and a statement that was spread over several lines is joined into "
        "one. The program itself is unchanged.",
        "One file is missing on purpose. config.py holds the real database password and encryption keys; config_env.py "
        "shows which settings it contains. Demo passwords are printed as stars, and icons are left out because they "
        "are pictures.",
    ]


# ---------------------------------------------------------------- printing
CODE_SIZE = 8
CHAR = CODE_SIZE * 0.55      # the width of one Consolas character
STARTS = re.compile(r"\s*(@\w|(async )?def |class |function \w|CREATE |INSERT |ALTER |\{%-? macro )")
NAME = re.compile(r"^(\s*(?:async def |def |class |function |CREATE TABLE IF NOT EXISTS |\{%-? macro ))(\w+)(.*)$", re.S)
TREE_WIDTH = 4390      # one of two columns, in twentieths of a point
BLUE, INK = RGBColor(0x1F, 0x6F, 0xC1), RGBColor(0x1E, 0x1E, 0x22)
GREY, PALE = RGBColor(0x59, 0x59, 0x60), RGBColor(0xA0, 0xA0, 0xA8)


def _fonts(style, name):
    rpr = style.element.get_or_add_rPr()
    f = rpr.find(qn("w:rFonts"))
    if f is None:
        f = OxmlElement("w:rFonts")
        rpr.append(f)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        f.set(qn(a), name)


def _style(doc, name, font, size, color, bold=False, before=0, after=0, indent=0.0, keep=True):
    s = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    s.font.name, s.font.size, s.font.color.rgb, s.font.bold = font, Pt(size), color, bold
    _fonts(s, font)
    pf = s.paragraph_format
    pf.space_before, pf.space_after, pf.line_spacing = Pt(before), Pt(after), 1.0
    pf.left_indent, pf.keep_with_next = Cm(indent), keep
    return s


def _before_spacing(style, e):
    """Borders, shading and tabs must come before the spacing in Word's paragraph settings."""
    ppr = style.element.get_or_add_pPr()
    nxt = next((x for x in (ppr.find(qn(f"w:{t}")) for t in ("spacing", "ind", "jc")) if x is not None), None)
    nxt.addprevious(e) if nxt is not None else ppr.append(e)


def _el(tag, **attrs):
    e = OxmlElement(f"w:{tag}")
    for k, v in attrs.items():
        e.set(qn(f"w:{k}"), v)
    return e


def add_styles(doc):
    # three divisions, each quieter than the one above: a tint with a slim bar at the left edge
    for name, font, size, color, before, after, bar, width, fill, pad in (
            ("Code Language", "Arial", 15, BLUE, 20, 6, "1F6FC1", "36", "E4EEF9", "5"),
            ("Code File", "Consolas", 9.5, INK, 13, 4, "0B736B", "24", "EEF5F4", "3"),
            ("Code Feature", "Arial", 8, BLUE, 9, 3, "8DB4DF", "18", "F5F8FC", "2")):
        st = _style(doc, name, font, size, color, True, before, after, 0.3)
        b = _el("pBdr")
        b.append(_el("top", val="single", sz="4", space=pad, color=fill))       # the tint's own colour: only padding
        b.append(_el("left", val="single", sz=width, space="6", color=bar))
        b.append(_el("bottom", val="single", sz="4", space=pad, color=fill))
        _before_spacing(st, b)
        _before_spacing(st, _el("shd", val="clear", color="auto", fill=fill))
    c = _style(doc, "Code", "Consolas", CODE_SIZE, INK, keep=False)
    c.paragraph_format.widow_control = False
    for name, size, color, bold, before, ind, keep in (
            ("Tree Main", 11, INK, True, 0, 0, True), ("Tree Language", 10, BLUE, True, 5, 0.4, True),
            ("Tree Feature", 8.5, INK, True, 1.5, 0.8, True), ("Tree File", 8.5, INK, False, 0, 1.2, False)):
        st = _style(doc, name, "Arial", size, color, bold, before, 0, ind, keep)
        tabs = _el("tabs")
        tabs.append(_el("tab", val="right", leader="dot", pos=str(TREE_WIDTH)))
        _before_spacing(st, tabs)


def _columns(section, n):
    cols = section._sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        section._sectPr.append(cols)
    cols.set(qn("w:num"), str(n))
    cols.set(qn("w:space"), "500")


def _short(path):
    return path.split("/", 1)[1] if path.startswith(("templates/", "sql/", "tests/", "static/")) else path


def _places(tree):
    """{(language, feature, file): [bookmark, ...]} in printing order, and the bookmark of every run."""
    places, marks, ids = {}, {}, {}
    for la, files in tree:
        for path, runs in files:
            for k, (feature, _) in enumerate(runs):
                key = (la, feature, path)
                n = ids.setdefault(key, len(ids) + 1)
                places.setdefault(key, []).append(f"c_{n}_{len(places.get(key, [])) + 1}")
                marks[path, k] = places[key][-1]
    return places, marks


def _bookmark(p, name, n):
    p._p.append(_el("bookmarkStart", id=str(n), name=name))
    p._p.append(_el("bookmarkEnd", id=str(n)))


def print_index(doc, add_field, tree):
    """Main folder -> language -> feature -> file, in two columns. dev/finish_project_report.ps1 fills in the pages."""
    places, _ = _places(tree)
    _columns(doc.add_section(WD_SECTION.CONTINUOUS), 2)
    doc.add_paragraph(MAIN, style="Tree Main")
    for la, files in tree:
        p = doc.add_paragraph(la + "\t", style="Tree Language")
        add_field(p.add_run(), f"PAGEREF c_lang_{la} \\h")
        for feature in STRUCTURE:
            here = [(path, places[la, feature, path]) for path, _ in files if (la, feature, path) in places]
            if here:
                doc.add_paragraph(feature, style="Tree Feature")
            for path, marks in here:
                p = doc.add_paragraph(_short(path) + "\t", style="Tree File")
                for i, m in enumerate(marks):
                    if i:
                        p.add_run(", ")
                    add_field(p.add_run(), f"PAGEREF {m} \\h")
    _columns(doc.add_section(WD_SECTION.NEW_PAGE), 1)


def _code_line(doc, number, line, before):
    q = doc.add_paragraph(style="Code")
    pf = q.paragraph_format
    # a long line continues under itself, two characters further in
    depth = min(len(line) - len(line.lstrip()), 40)
    pf.left_indent = Pt((len(number) + depth + 2) * CHAR)
    pf.first_line_indent = -pf.left_indent
    if STARTS.match(line):
        pf.keep_with_next = True
        if before and not before.lstrip().startswith("@"):
            pf.space_before = Pt(5)
    q.add_run(number).font.color.rgb = PALE
    m = NAME.match(line)
    if m:
        q.add_run(m.group(1))
        q.add_run(m.group(2)).bold = True
        q.add_run(m.group(3))
    elif line:
        r = q.add_run(line)
        if line.lstrip().startswith('"""') and line.endswith('"""') and line.count('"""') == 2:
            r.italic, r.font.color.rgb = True, GREY


def print_code(doc, tree):
    _, marks = _places(tree)
    n = 1000
    for la, files in tree:
        p = doc.add_paragraph(la, style="Code Language")
        _bookmark(p, f"c_lang_{la}", n)
        for path, runs in files:
            p = doc.add_paragraph(_short(path), style="Code File")
            total = sum(c.count("\n") for _, c in runs)
            w, row, before = len(str(total)), 0, ""
            for k, (feature, code) in enumerate(runs):
                n += 1
                if len(runs) > 1:
                    p = doc.add_paragraph(feature, style="Code Feature")
                _bookmark(p, marks[path, k], n)
                for line in code.rstrip("\n").split("\n"):
                    row += 1
                    _code_line(doc, f"{row:>{w}}  ", line, before)
                    before = line
        n += 1
