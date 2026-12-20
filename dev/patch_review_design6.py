"""Design 6.0 review fixes: Doctor report in the sidebar, translated screen-reader labels."""
import io, os
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "HealthPortfolio")

def patch(rel, pairs):
    p = os.path.join(APP, rel)
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)

patch("templates/base.html", [
    ("{% set _nav_record = ('record_page', 'docs.documents', 'phone.medicine_chart') %}",
     "{% set _nav_record = ('record_page', 'docs.documents', 'phone.medicine_chart', 'report_page') %}"),
    ("      {{ side('phone.medicine_chart', 'Medicine chart', 'pill') }}\n",
     "      {{ side('phone.medicine_chart', 'Medicine chart', 'pill') }}\n      {{ side('report_page', 'Doctor report', 'print') }}\n"),
    ('<span class="count" aria-label="{{ open_alert_count }} open">',
     '<span class="count" aria-label="{{ _(\'{n} open\').format(n=open_alert_count) }}">'),
    ('<span class="count" aria-label="{{ open_alert_count }} open alerts">',
     '<span class="count" aria-label="{{ _(\'{n} open alerts\').format(n=open_alert_count) }}">'),
    ('aria-label="Dismiss" data-dismiss', 'aria-label="{{ _(\'Dismiss\') }}" data-dismiss'),
])
patch("i18n.py", [(
    '    "Like blood pressure 120/80": "जैसे ब्लड प्रेशर 120/80", "Sleep, steps, weight": "नींद, कदम, वज़न",\n',
    '    "Like blood pressure 120/80": "जैसे ब्लड प्रेशर 120/80", "Sleep, steps, weight": "नींद, कदम, वज़न",\n'
    '    "{n} open": "{n} खुले", "{n} open alerts": "{n} खुली चेतावनियाँ", "Dismiss": "बंद करें",\n')])
print("patched")
