"""Rebuilds Health_Portfolio_Project.md from dev/guide_template.md and the current project files.

    python dev/build_guide.py                 writes Health_Portfolio_Project.md in the project root
    python dev/build_guide.py OUT.md          writes somewhere else

The guide shows every file in full. config.py is replaced by dev/config_template.py (no password,
placeholder secret key), and the build stops if your real MySQL password, SECRET_KEY or data key would end up in it.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROJECT = os.path.join(ROOT, "HealthPortfolio")
TEMPLATE = os.path.join(HERE, "guide_template.md")
ORIGINAL = os.path.join(ROOT, "Health_Portfolio_Project_v1_original.md")   # source of the 35-test table
CLEAN_CONFIG = os.path.join(HERE, "config_template.py")

ORDER = ["base.html", "_macros.html", "login.html", "register.html", "recovery_code.html",
         "forgot_password.html", "dashboard.html", "more.html", "_result_form_fields.html", "health_data.html",
         "health_edit.html", "lab_report.html", "import_report.html", "history.html", "lifestyle.html", "record.html",
         "checkups.html",
         "guidance.html", "alerts.html",
         "profile.html", "error.html", "notice.html", "offline.html",
         "login_code.html", "two_step.html", "privacy.html", "notice_update.html", "rights.html",
         "family.html", "claim.html", "documents.html", "share.html", "share_pin.html", "share_view.html",
         "phone_import.html", "medicine_chart.html", "leaflet.html", "privacy_hi.html",
         "locker/locker.html", "locker/card.html",
         "hospital/hospital_base.html", "hospital/login.html", "hospital/password.html", "hospital/home.html",
         "hospital/find.html", "hospital/request.html", "hospital/patient.html", "hospital/emergency.html",
         "hospital/staff.html", "hospital/reviews.html", "hospital/terms.html", "hospital/pilot.html"]


def secrets():
    """The real password and secret key from config.py, so they can be kept out of anything shared.
    Values shorter than 8 characters are left out: a short password can be an ordinary word that
    also appears in commands such as 'mysql -u ...', so searching for it would give false alarms.
    The DB_PASSWORD check in assert_clean covers that case."""
    sys.path.insert(0, PROJECT)
    import config
    keys = list(getattr(config, "DATA_KEYS", {}).values())      # version 4.1 data keys
    return [s for s in (config.DB_PASSWORD, config.SECRET_KEY, *keys) if s and len(s) >= 8]


DEFAULT_PASSWORD_RE = re.compile(r"""DB_PASSWORD["']\s*,\s*["']([^"']*)["']""")


def assert_clean(text, where):
    for s in secrets():
        if s in text:
            sys.exit(f"STOP: {where} contains a value from your real config.py. Nothing written.")
    # an empty default, or a placeholder such as "your-mysql-password" in the README, is fine
    if any(v and not v.startswith("your-") for v in DEFAULT_PASSWORD_RE.findall(text)):
        sys.exit(f"STOP: {where} has a DB_PASSWORD default that is not empty. Nothing written.")


def block(rel, lang):
    path = CLEAN_CONFIG if rel == "config.py" else os.path.join(PROJECT, rel)
    text = open(path, encoding="utf-8").read().rstrip("\n")
    assert "```" not in text, rel
    return f"```{lang}\n{text}\n```"


def build():
    tpl = open(TEMPLATE, encoding="utf-8").read()
    orig = open(ORIGINAL, encoding="utf-8").read()
    tests = orig[orig.index("| test_id | category_id"):orig.index("### 4.3")].strip()
    tpl = tpl.replace("@@TESTS_TABLE@@", tests)

    tdir = os.path.join(PROJECT, "templates")
    have = {os.path.relpath(os.path.join(d, f), tdir).replace(os.sep, "/")
            for d, _, files in os.walk(tdir) for f in files if f.endswith(".html")}
    assert have == set(ORDER), f"templates differ from ORDER, add/remove in build_guide.py: {have ^ set(ORDER)}"
    parts = [f"### 7.{i} `templates/{name}`\n\n" + block(f"templates/{name}", "html")
             for i, name in enumerate(ORDER, 1)]
    tpl = tpl.replace("@@TEMPLATES@@", "\n\n".join(parts))

    tpl = re.sub(r"@@FILE (\S+) (\S+)@@", lambda m: block(m.group(1), m.group(2)), tpl)
    assert "@@" not in tpl
    assert_clean(tpl, "the guide")
    return tpl


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "Health_Portfolio_Project.md")
    text = build()
    open(out, "w", encoding="utf-8", newline="\n").write(text)
    print("wrote", out, "lines:", text.count("\n"))
