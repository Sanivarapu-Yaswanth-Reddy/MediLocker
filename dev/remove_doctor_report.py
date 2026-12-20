"""Removes the printable doctor report (/report) from the app (8 Dec 2026, you asked). Sharing (share links) and
MediLocker (hospital access) stay: they never used the report page.

    python dev/remove_doctor_report.py
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "HealthPortfolio")


def patch(rel, pairs, root=APP):
    path = os.path.join(root, rel)
    s = io.open(path, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:80])
        s = s.replace(a, b)
    io.open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("app.py", [(
    '''# ====================================================================== report and export


@app.route("/report")
@login_required
def report_page():
    user = g.user
    rows = user_records(user)
    latest = latest_per_test(rows)
    by_category = {}
    for r in sorted(latest, key=lambda r: (r["category_id"], r["test_id"])):
        by_category.setdefault(r["category_name"], []).append(r)
    meds = current_medications(user["user_id"])
    conditions = active_conditions(user["user_id"])
    flags = condition_flags([c["name"] for c in conditions])
    return render_template("report.html", user=user, by_category=by_category, total=len(rows),
                           abnormal=[r for r in latest if r["status"] in ("LOW", "HIGH")],
                           age=calc_age(user["date_of_birth"], date.today()),
                           body=bmi(user["height_cm"], user["weight_kg"]),
                           month=lifestyle_summary(user, 30), meds=meds, conditions=conditions,
                           allergies=allergies_of(user["user_id"], "substance, reaction, severity"),
                           risk=heart_risk_for(user, latest, flags, meds),
                           generated=datetime.now())
''',
    '''# ====================================================================== export
''')])

patch(os.path.join("templates", "base.html"), [
    ("{% set _nav_record = ('record_page', 'docs.documents', 'phone.medicine_chart', 'report_page') %}",
     "{% set _nav_record = ('record_page', 'docs.documents', 'phone.medicine_chart') %}"),
    ("      {{ side('report_page', 'Doctor report', 'print') }}\n", ""),
])
patch(os.path.join("templates", "dashboard.html"), [
    ("  {% if tests_tracked %}<div class=\"actions\"><a class=\"btn ghost\" href=\"{{ url_for('report_page') }}\">"
     "{{ icon('print') }} {{ _('Doctor report') }}</a></div>{% endif %}\n", ""),
    ("so your doctor report and check-up plan fit you.", "so your check-up plan and heart risk fit you."),
])
patch(os.path.join("templates", "more.html"), [
    ("  {{ row('report_page', 'Doctor report', 'print', 'One page to take to your doctor', 'gray') }}\n", ""),
])
patch(os.path.join("templates", "profile.html"), [
    ("    <a class=\"btn ghost\" href=\"{{ url_for('report_page') }}\">Printable doctor report</a>\n", ""),
])
patch(os.path.join("templates", "record.html"), [
    ("They appear on your doctor report and shape your check-up plan and heart risk.",
     "They shape your check-up plan and heart risk, and hospitals see them when you approve a MediLocker request."),
    ("    <a class=\"btn ghost\" href=\"{{ url_for('report_page') }}\">Doctor report</a>\n", ""),
])
patch("i18n.py", [('"Doctor report": "डॉक्टर के लिए रिपोर्ट", ', "")])

os.remove(os.path.join(APP, "templates", "report.html"))
print("deleted templates/report.html")

# developer scripts
patch("build_guide.py", [('"profile.html", "report.html", ', '"profile.html", ')], root=HERE)
patch("attack_suite.py", [('"/export", "/report", ', '"/export", ')], root=HERE)
patch("e2e.py", [
    ('"/alerts?show=bad", "/profile", "/report"]:', '"/alerts?show=bad", "/profile"]:'),
    ('"/history?test_id=34", "/report", "/dashboard",', '"/history?test_id=34", "/dashboard",'),
    ('check("Metformin" in c9.get("/report").get_data(as_text=True), "current medicine on doctor report")',
     'check("Metformin" in c9.get("/record").get_data(as_text=True).split(\'id="medicines"\')[1], "current medicine on my record")'),
    ('''check("Metformin" not in c9.get("/report").get_data(as_text=True).split("Current medicines")[1].split("</section>")[0],
      "stopped medicine leaves the report's current list")
html = c9.get("/report").get_data(as_text=True)
check("Penicillin" in html and "Amlodipine" in html and "Estimated 10-year cardiovascular risk" in html, "report shows allergy, medicine, risk")''',
     '''check(c9.get("/report").status_code == 404, "doctor report removed (8 Dec 2026)")'''),
], root=HERE)

# The report's styles were removed afterwards by remove_doctor_report_css.py.
