"""The doctor-report removal (remove_doctor_report.py + remove_doctor_report_css.py) for the copy on PythonAnywhere,
which has no dev/ folder. Only app files; Hindi written as escapes so the file can be typed into the web console.

    python3.13 server_remove_report.py ~/Health_Portfolio_App/HealthPortfolio
"""
import os
import sys

APP = os.path.expanduser(sys.argv[1])
NL = chr(10)
EDITS = {
    "templates/base.html": [
        ("{% set _nav_record = ('record_page', 'docs.documents', 'phone.medicine_chart', 'report_page') %}",
         "{% set _nav_record = ('record_page', 'docs.documents', 'phone.medicine_chart') %}"),
        ("      {{ side('report_page', 'Doctor report', 'print') }}" + NL, ""),
    ],
    "templates/dashboard.html": [
        ("  {% if tests_tracked %}<div class=\"actions\"><a class=\"btn ghost\" href=\"{{ url_for('report_page') }}\">"
         "{{ icon('print') }} {{ _('Doctor report') }}</a></div>{% endif %}" + NL, ""),
        ("so your doctor report and check-up plan fit you.", "so your check-up plan and heart risk fit you."),
    ],
    "templates/more.html": [
        ("  {{ row('report_page', 'Doctor report', 'print', 'One page to take to your doctor', 'gray') }}" + NL, ""),
    ],
    "templates/profile.html": [
        ("    <a class=\"btn ghost\" href=\"{{ url_for('report_page') }}\">Printable doctor report</a>" + NL, ""),
    ],
    "templates/record.html": [
        ("They appear on your doctor report and shape your check-up plan and heart risk.",
         "They shape your check-up plan and heart risk, and hospitals see them when you approve a MediLocker request."),
        ("    <a class=\"btn ghost\" href=\"{{ url_for('report_page') }}\">Doctor report</a>" + NL, ""),
    ],
    "i18n.py": [
        ("\"Doctor report\": \"डॉक्टर के लिए "
         "रिपोर्ट\", ", ""),
    ],
    "static/css/style.css": [
        (".report { background: var(--surface); border: 1px solid var(--sep); border-radius: var(--radius); padding: 30px; }" + NL, ""),
        (".report-head { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; border-bottom: 2px solid "
         "var(--text); padding-bottom: 12px; margin-bottom: 16px; }" + NL, ""),
        (".report-head p { margin: 0; }" + NL, ""),
        (".report section { margin-bottom: 18px; }" + NL, ""),
        (".report-flags { margin: 0; padding-left: 20px; }" + NL, ""),
        (".report tr.flag td { font-weight: 600; }" + NL, ""),
        (".report-foot { font-size: .8rem; color: var(--muted); border-top: 1px solid var(--sep); padding-top: 10px; }" + NL, ""),
        ("18. reading pages, report, privacy", "18. reading pages, privacy"),
        ("  .panel, .report { border: 0; padding: 0; box-shadow: none; }", "  .panel { border: 0; padding: 0; box-shadow: none; }"),
    ],
}


def cut_route(s):
    """app.py: drop the /report route (from its decorator to the next blank-line-separated def)."""
    start = s.index("@app.route(\"/report\")")
    end = s.index(NL + NL + NL + "def csv_safe(", start)
    s = s[:start] + s[end + 3:]
    return s.replace("# ====================================================================== report and export",
                     "# ====================================================================== export")


def main():
    for rel, pairs in EDITS.items():
        p = os.path.join(APP, rel)
        s = open(p, encoding="utf-8").read()
        for a, b in pairs:
            assert s.count(a) == 1, (rel, a[:60])
            s = s.replace(a, b)
        open(p, "w", encoding="utf-8", newline="").write(s)
    p = os.path.join(APP, "app.py")
    s = open(p, encoding="utf-8").read()
    open(p, "w", encoding="utf-8", newline="").write(cut_route(s))
    os.remove(os.path.join(APP, "templates", "report.html"))
    print("REPORT REMOVED")


if __name__ == "__main__":
    main()
