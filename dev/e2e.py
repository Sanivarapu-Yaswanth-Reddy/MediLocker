"""Scenario tests through Flask's test client.

    python dev/e2e.py                      SQLite stand-in, fresh database every run (no MySQL needed)
    python dev/e2e.py PATH/TO/HealthPortfolio

Against real MySQL, on a throwaway database only (never the real 'healthcare' one):
    $env:TARGET_DB="healthcare_test"; python dev/run_sql.py sql/01_schema.sql sql/02_reference_data.sql
    $env:DB_NAME="healthcare_test"; python dev/e2e.py
    python dev/run_sql.py --raw dev/drop_test.sql
"""
import re, sys, os, tempfile
import datetime as datetime_mod
from datetime import date, timedelta

sp = os.path.dirname(os.path.abspath(__file__))
project = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(sp, "..", "HealthPortfolio"))
if os.environ.get("DB_NAME") == "healthcare_test":      # real MySQL, throwaway database
    sys.path.insert(0, project)
    os.chdir(project)
    import seed_demo
    seed_demo.main()
else:                                                   # SQLite stand-in, rebuilt and re-seeded each run
    dbfile = os.path.join(tempfile.gettempdir(), "health_portfolio_e2e.db")
    if os.path.exists(dbfile):
        os.remove(dbfile)
    sys.argv = ["x", project, dbfile]
    exec(open(os.path.join(sp, "run_sqlite.py"), encoding="utf-8").read())
from app import app  # noqa
import db as dbm

app.config["TESTING"] = True
fails = []


def check(cond, label):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


def token(c, url):
    html = c.get(url).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def sql(q, args=()):
    with app.app_context():
        return dbm.query(q, args)


def find(rows, **want):
    """The first row whose (decrypted) columns match: the database can't search encrypted text."""
    for r in rows:
        if all((r[k] == v) if not callable(v) else v(r[k]) for k, v in want.items()):
            return r
    raise IndexError(f"no row with {want}")


import fieldcrypt  # noqa: E402
import privacy as PRIV  # noqa: E402


def raw(q, args=()):
    """Rows exactly as stored (db.query would decrypt them)."""
    with app.app_context():
        cur = dbm.get_db().cursor(dictionary=True)
        cur.execute(q, args)
        rows = cur.fetchall()
        cur.close()
        return rows


def patient_client(username, pw="Other1234x"):
    """A new patient account, logged in (for 'someone else' checks)."""
    cl = app.test_client()
    cl.environ_base["REMOTE_ADDR"] = "10.42.0.1"
    cl.post("/register", data={"csrf_token": token(cl, "/register"), "username": username, "name": "Someone Else", "password": pw,
                               "confirm_password": pw, "date_of_birth": "1980-01-01", "gender": "MALE", "activity_level": "Light",
                               "height_cm": "", "weight_kg": "", "consent": "yes"})
    login(cl, username, pw)
    return cl


def login(c, user="demo_asha", pw="Demo1234"):
    t = token(c, "/login")
    return c.post("/login", data={"csrf_token": t, "username": user, "password": pw})


today = date.today()
c = app.test_client()

# ---- security basics
r = c.get("/dashboard")
check(r.status_code == 302 and "/login?next=/dashboard" in r.headers["Location"], "logged-out redirect keeps next")
r = c.post("/login", data={"username": "demo_asha", "password": "Demo1234"})
check(r.status_code == 400, "POST without CSRF token rejected")
t = token(c, "/login")
r = c.post("/login?next=//evil.com", data={"csrf_token": t, "username": "demo_asha", "password": "Demo1234"})
check(r.headers["Location"].endswith("/dashboard"), "open redirect blocked")
r = c.get("/dashboard")
check(r.headers.get("Cache-Control") == "no-store", "no-store cache header")
check("Content-Security-Policy" in r.headers, "CSP header")
check(c.get("/nope").status_code == 404, "404 page")
check(c.get("/logout").status_code == 405, "logout needs POST")
uid = sql("SELECT user_id FROM users WHERE username='demo_asha'")[0]["user_id"]
ravi = sql("SELECT user_id FROM users WHERE username='demo_ravi'")[0]["user_id"]
rrec = sql("SELECT record_id FROM health_records WHERE user_id=%s LIMIT 1", (ravi,))[0]["record_id"]
t = token(c, "/health")
r = c.post(f"/health/{rrec}/delete", data={"csrf_token": t})
check(sql("SELECT COUNT(*) n FROM health_records WHERE record_id=%s", (rrec,))[0]["n"] == 1, "cannot delete another user's result")
check(c.get(f"/health/{rrec}/edit").status_code == 404, "cannot open another user's result")


def add(test_id, value, d, confirmed=None, follow=True):
    t = token(c, "/health")
    data = {"csrf_token": t, "test_id": str(test_id), "value": str(value), "test_date": d.isoformat(), "remarks": ""}
    if confirmed:
        data["confirmed"] = confirmed
    return c.post("/health", data=data, follow_redirects=follow)


def open_alerts(test_id):
    return sql("SELECT alert_id, record_id, message FROM health_alerts WHERE user_id=%s AND test_id=%s AND is_resolved=0",
               (uid, test_id))


# ---- validation edge cases
check("not possible" in add(1, "98.6", today).get_data(as_text=True), "°F temperature refused with hint")
check("cannot be in the future" in add(22, "30", today + timedelta(days=1)).get_data(as_text=True), "future date refused")
check("must be a number" in add(22, "abc", today).get_data(as_text=True), "text value refused")
check("must be a number" in add(22, "1e99999", today).get_data(as_text=True), "huge exponent handled")
check("use a dot for decimals" in add(22, "3,5", today).get_data(as_text=True), "single form: decimal comma refused")
check("must be a number" in add(22, "١٢", today).get_data(as_text=True), "non-ASCII digits refused")
check("Please choose a test" in add(999, "5", today).get_data(as_text=True), "unknown test refused")
check("before your date of birth" in add(22, "30", date(1980, 1, 1)).get_data(as_text=True), "date before birth refused")

# ---- alert lifecycle (Vitamin D = 22)
y = today - timedelta(days=1)
html = add(22, 15, y).get_data(as_text=True)
check("An alert was created" in html, "LOW result creates alert")
check(len(open_alerts(22)) == 1, "exactly one open alert")
html = add(22, 40, today).get_data(as_text=True)
check("earlier alert was closed" in html, "newer normal result closes alert")
check(len(open_alerts(22)) == 0, "no open Vit D alerts")
newest = sql("SELECT record_id FROM health_records WHERE user_id=%s AND test_id=22 AND test_date=%s", (uid, today))[0]["record_id"]
t = token(c, "/health")
html = c.post(f"/health/{newest}/delete", data={"csrf_token": t}, follow_redirects=True).get_data(as_text=True)
check("alert is open again" in html, "deleting newest reopens previous alert")
check(len(open_alerts(22)) == 1, "one open alert after delete")
# same-day replace needs confirmation
html = add(22, 10, y).get_data(as_text=True)
check("Saving will replace it" in html, "same-day replace asks first")
key = re.search(r'name="confirmed" value="([^"]+)"', html).group(1)
html = add(22, 10, y, confirmed=key).get_data(as_text=True)
check("Updated" in html and "alert for this test was updated" in html, "confirmed replace updates alert")
check("10 ng/mL" in open_alerts(22)[0]["message"], "alert text follows new value")
# changing a value after confirming must ask again
html = add(22, 11, y, confirmed=key).get_data(as_text=True)
check("Saving will replace it" in html, "stale confirmation not reused")
# back-dated result does not touch alerts
before = open_alerts(22)
html = add(22, 5, today - timedelta(days=200)).get_data(as_text=True)
check("does not change your alerts" in html and open_alerts(22) == before, "back-dated result leaves alerts alone")
# edit latest to normal closes alert
rid = sql("SELECT record_id FROM health_records WHERE user_id=%s AND test_id=22 AND test_date=%s", (uid, y))[0]["record_id"]
t = token(c, f"/health/{rid}/edit")
c.post(f"/health/{rid}/edit", data={"csrf_token": t, "value": "35", "test_date": y.isoformat(), "remarks": "retest"})
check(len(open_alerts(22)) == 0, "editing to normal closes alert")
# edit into a date that already has a result
other = sql("SELECT test_date FROM health_records WHERE user_id=%s AND test_id=22 AND record_id<>%s LIMIT 1", (uid, rid))[0]["test_date"]
html = c.post(f"/health/{rid}/edit", data={"csrf_token": t, "value": "35", "test_date": other.isoformat()}).get_data(as_text=True)
check("already have a" in html, "edit date clash refused")

# ---- pages render
for url in ["/dashboard", "/health", "/health?status=LOW", "/health?page=99", "/history", "/history?test_id=22",
            "/history?test_id=22&metric=steps", "/history?metric=sleep_hours", "/history?metric=evil", "/history?test_id=abc",
            "/lifestyle", "/guidance", "/alerts", "/alerts?show=all", "/alerts?show=bad", "/profile"]:
    check(c.get(url).status_code == 200, f"GET {url}")

# ---- lifestyle merge + validation
t = token(c, "/lifestyle")
d = (today - timedelta(days=60)).isoformat()
c.post("/lifestyle", data={"csrf_token": t, "mode": "add", "record_date": d, "sleep_hours": "7"})
c.post("/lifestyle", data={"csrf_token": t, "mode": "add", "record_date": d, "steps": "9000"})
row = sql("SELECT sleep_hours, steps FROM lifestyle_records WHERE user_id=%s AND record_date=%s", (uid, d))[0]
check(float(row["sleep_hours"]) == 7 and row["steps"] == 9000, "adding to a day merges values")
html = c.post("/lifestyle", data={"csrf_token": t, "mode": "add", "record_date": d, "exercise_minutes": "1100"}).get_data(as_text=True)
check("24 hours" in html, "sleep + exercise > 24h refused after merge")
c.post("/lifestyle", data={"csrf_token": t, "mode": "edit", "record_date": d, "sleep_hours": "", "steps": "9000"})
row = sql("SELECT sleep_hours FROM lifestyle_records WHERE user_id=%s AND record_date=%s", (uid, d))[0]
check(row["sleep_hours"] is None, "edit mode can clear a value")
html = c.post("/lifestyle", data={"csrf_token": t, "mode": "add", "record_date": d}).get_data(as_text=True)
check("at least one value" not in html, "add with nothing new keeps existing day")
check(c.get("/lifestyle?edit=not-a-date", follow_redirects=True).status_code == 200, "bad edit date handled")

# ---- a remark that looks like a spreadsheet formula is saved as text; the CSV downloads are gone (8 Dec 2026)
rec = sql("SELECT record_id, test_date FROM health_records WHERE user_id=%s AND test_id=2 ORDER BY test_date DESC LIMIT 1", (uid,))[0]
rid = rec["record_id"]
t = token(c, f"/health/{rid}/edit")
c.post(f"/health/{rid}/edit", data={"csrf_token": t, "value": "70", "test_date": rec["test_date"].isoformat(),
                                    "remarks": "=HYPERLINK(\"x\")"})
check('=HYPERLINK(\\"x\\")' in c.get("/export/everything.json").get_data(as_text=True), "a formula-like remark is kept as plain text in the JSON copy")
check(all(c.get(u).status_code == 404 for u in ("/export/results.csv", "/export/lifestyle.csv", "/export/record.csv")),
      "CSV downloads removed (8 Dec 2026)")

# ---- profile: gender change re-checks alerts, DOB after first entry refused
t = token(c, "/profile")
prof = {"csrf_token": t, "action": "details", "name": "Asha (demo)", "date_of_birth": "2015-01-01",
        "gender": "FEMALE", "activity_level": "Light", "height_cm": "162", "weight_kg": "58.5"}
check("at least 18" in c.post("/profile", data=prof).get_data(as_text=True), "profile DOB under 18 refused")
add(25, "9.5", date(2000, 1, 1))          # an old lab result from 2000 (Asha was born 1992)
prof["date_of_birth"] = "2001-06-01"
check("must be before that" in c.post("/profile", data=prof).get_data(as_text=True), "DOB after first entry refused")
prof["height_cm"], prof["weight_kg"] = "100", "350"
prof["date_of_birth"] = "1992-04-12"
check("do not look right" in c.post("/profile", data=prof).get_data(as_text=True), "impossible BMI refused")
# Hemoglobin 12.6 is normal for FEMALE (12.1-15.1) but low for MALE (13.8-17.2)
prof["height_cm"], prof["weight_kg"], prof["gender"] = "162", "58.5", "MALE"
c.post("/profile", data=prof)
check(len(open_alerts(7)) == 1, "gender change creates alert for newly-low hemoglobin")
prof["gender"] = "OTHER"
c.post("/profile", data=prof)
check(len(open_alerts(7)) == 0, "OTHER uses combined range, alert closed")
prof["gender"] = "FEMALE"
c.post("/profile", data=prof)

# ---- password change logs out other sessions
c2 = app.test_client()
login(c2)
check(c2.get("/dashboard").status_code == 200, "second session logged in")
t = token(c, "/profile")
r = c.post("/profile", data={"csrf_token": t, "action": "password", "current_password": "Demo1234",
                             "new_password": "NewPass123", "confirm_password": "NewPass123"}, follow_redirects=True)
check("Password changed" in r.get_data(as_text=True), "password changed")
check(c.get("/dashboard").status_code == 200, "this session stays logged in")
check(c2.get("/dashboard").status_code == 302, "other session logged out")

# ---- lockout and recovery
c3 = app.test_client()
for i in range(5):
    login(c3, pw="wrong" + str(i))
html = login(c3, pw="NewPass123").get_data(as_text=True)
check("Too many failed attempts" in html, "account locked after 5 failures")
sql("SELECT 1")
with app.app_context():
    dbm.execute("UPDATE users SET locked_until=NULL, failed_logins=0 WHERE user_id=%s", (uid,)); dbm.commit()
# recovery code reset
t = token(c, "/profile")
r = c.post("/profile", data={"csrf_token": t, "action": "recovery", "current_password": "NewPass123"}, follow_redirects=True)
code = re.search(r'id="recovery-code">([^<]+)<', r.get_data(as_text=True)).group(1)
check(len(code) == 19, "new recovery code shown")
check("recovery-code" not in c.get("/recovery-code", follow_redirects=True).get_data(as_text=True), "code shown only once")
c4 = app.test_client()
t = token(c4, "/forgot-password")
bad = c4.post("/forgot-password", data={"csrf_token": t, "step": "verify", "username": "demo_asha",
                                         "recovery_code": "AAAA-BBBB-CCCC-DDDD"}).get_data(as_text=True)
check("not correct" in bad, "wrong recovery code refused")
check("Please enter your username" in c4.post("/forgot-password", data={"csrf_token": t, "step": "verify", "username": "demo_asha",
      "recovery_code": ""}).get_data(as_text=True), "empty recovery code refused")
r = c4.post("/forgot-password", data={"csrf_token": t, "step": "reset", "password": "Reset1234",
                                       "confirm_password": "Reset1234"}, follow_redirects=True)
check("Please enter your code again" in r.get_data(as_text=True), "step 2 without verified code refused")
r = c4.post("/forgot-password", data={"csrf_token": t, "step": "verify", "username": "DEMO_ASHA",
                                       "recovery_code": code.lower().replace("-", " ")}, follow_redirects=True)
check("Choose a new password" in r.get_data(as_text=True), "recovery code accepted (case/dashes ignored)")
r = c4.post("/forgot-password", data={"csrf_token": t, "step": "reset", "password": "Reset1234",
                                       "confirm_password": "Reset12345"}).get_data(as_text=True)
check("do not match" in r and "Choose a new password" in r, "mismatch keeps you on step 2 (no retyping the code)")
r = c4.post("/forgot-password", data={"csrf_token": t, "step": "reset", "password": "short1",
                                       "confirm_password": "short1"}).get_data(as_text=True)
check("Choose a new password" in r and "at least 8" in r, "weak password re-asks on step 2")
r = c4.post("/forgot-password", data={"csrf_token": t, "step": "reset", "password": "Reset1234",
                                       "confirm_password": "Reset1234"}, follow_redirects=True)
html = r.get_data(as_text=True)
check("Password changed" in html and "demo_asha" in html, "reset sets password and shows new code with username")
check(c.get("/dashboard").status_code == 302, "reset logs out old sessions")
t = token(c4, "/forgot-password")
r = c4.post("/forgot-password", data={"csrf_token": t, "step": "verify", "username": "demo_asha",
                                       "recovery_code": code}).get_data(as_text=True)
check("not correct" in r, "used recovery code no longer works")
c5 = app.test_client()
check(login(c5, pw="Reset1234").status_code == 302, "login with reset password")
# ticket expires
c8 = app.test_client()
with c8.session_transaction() as s:
    s["reset"] = {"uid": uid, "mark": "x" * 16, "until": "2000-01-01T00:00:00"}
t = token(c8, "/forgot-password")
check("Choose a new password" not in c8.get("/forgot-password").get_data(as_text=True), "expired/forged reset ticket ignored")
# inactivity logout
with c5.session_transaction() as s:
    s["seen"] = s["seen"] - 61 * 60
r = c5.get("/dashboard", follow_redirects=True)
check("without activity" in r.get_data(as_text=True), "logged out after 60 idle minutes")
login(c5, pw="Reset1234")

# ---- full lab report form (as demo_asha, client c5)
lr_day = today - timedelta(days=3)
def lab(data, follow=True):
    t = token(c5, "/health/lab-report")
    return c5.post("/health/lab-report", data=dict({"csrf_token": t}, **data), follow_redirects=follow)
html = c5.get("/health/lab-report").get_data(as_text=True)
check(html.count("data-lab-row") == 48, "lab report lists all 48 tests")
html = lab({"test_date": lr_day.isoformat()}).get_data(as_text=True)
check("Type at least one value" in html, "empty lab report refused")
html = lab({"test_date": (today + timedelta(days=2)).isoformat(), "v-7": "13"}).get_data(as_text=True)
check("cannot be in the future" in html, "future report date refused")
n_before = sql("SELECT COUNT(*) n FROM health_records WHERE user_id=%s", (uid,))[0]["n"]
html = lab({"test_date": lr_day.isoformat(), "v-7": "13", "v-1": "98.6", "v-8": "5,4", "v-9": "abc"}).get_data(as_text=True)
check("3 values need fixing" in html and "Nothing has been saved" in html, "bad rows block the whole report")
check("use a dot for decimals" in html, "decimal comma refused with hint (5,4 is not 54)")
check('value="13"' in html and 'value="5,4"' in html, "typed values kept after an error")
check(sql("SELECT COUNT(*) n FROM health_records WHERE user_id=%s", (uid,))[0]["n"] == n_before, "nothing saved on error")
data = {"test_date": lr_day.isoformat(), "lab": "City Lab", "v-7": "13", "v-8": "4.6", "v-9": "7,200",
        "v-32": "250", "v-33": "1.2", "n-33": "fasting", "v-999": "5"}
html = lab(data).get_data(as_text=True)
check("Please check the value marked in yellow" in html, "unit warning (HDL 1.2 looks like mmol/L) asks first")
key = re.search(r'name="confirmed" value="([^"]+)"', html).group(1)
html = lab(dict(data, confirmed=key, **{"v-32": "260"})).get_data(as_text=True)
check("marked in yellow" in html, "changed report needs a fresh confirmation")
key = re.search(r'name="confirmed" value="([^"]+)"', html).group(1)
r = lab(dict(data, confirmed=key, **{"v-32": "260"}), follow=False)
check(r.status_code == 302 and f"date={lr_day.isoformat()}" in r.headers["Location"], "saved report goes to that date")
html = c5.get(r.headers["Location"]).get_data(as_text=True)
check("5 new results saved" in html and "Results from" in html, "summary flash + date filter")
rows = sql("SELECT test_id, value, remarks FROM health_records WHERE user_id=%s AND test_date=%s ORDER BY test_id", (uid, lr_day))
check([r["test_id"] for r in rows if (r["remarks"] or "").startswith("City Lab")] == [7, 8, 9, 32, 33]
      and not any(r["test_id"] == 999 for r in rows), "exactly the typed tests saved (unknown v-999 ignored)")
check(float([r for r in rows if r["test_id"] == 9][0]["value"]) == 7200, "thousands comma read as 7200")
check([r["remarks"] for r in rows if r["test_id"] == 33][0] == "City Lab · fasting", "lab name + row note combined")
check([r["remarks"] for r in rows if r["test_id"] == 7][0] == "City Lab", "lab name used as remark")
check(len(sql("SELECT 1 FROM health_alerts WHERE user_id=%s AND test_id=32 AND is_resolved=0", (uid,))) == 1, "HIGH cholesterol opened alert")
# open the saved report again: values filled in
html = c5.get(f"/health/lab-report?date={lr_day.isoformat()}").get_data(as_text=True)
check('value="260"' in html and "Edit the report from" in html, "saved report re-opens with values")
r = lab({"test_date": lr_day.isoformat(), "loaded": lr_day.isoformat(), "v-7": "13", "n-7": "City Lab"})
check("Nothing changed" in r.get_data(as_text=True), "re-saving same values changes nothing")
html = lab({"test_date": lr_day.isoformat(), "v-7": "14", "n-7": "City Lab", "v-10": "250000"}).get_data(as_text=True)
check("Replaces the 13" in html, "changing a saved value asks first")
key = re.search(r'name="confirmed" value="([^"]+)"', html).group(1)
html = lab({"test_date": lr_day.isoformat(), "v-7": "14", "n-7": "City Lab", "v-10": "250000", "confirmed": key}).get_data(as_text=True)
check("1 new result saved and 1 result updated" in html, "mixed new + updated summary")
check(c5.get("/health/lab-report?date=2999-01-01").status_code == 200, "future ?date ignored safely")
check(c5.get("/health/lab-report?date=junk").status_code == 200, "junk ?date ignored safely")
check(c5.get("/health?date=junk").status_code == 200, "junk date filter ignored")
# another user's report date shows none of their values
c9 = app.test_client(); login(c9, "demo_ravi")
check('value="260"' not in c9.get(f"/health/lab-report?date={lr_day.isoformat()}").get_data(as_text=True), "lab report is per user")

# ==== version 3 (as demo_ravi, client c9)
ruid = ravi
for url in ["/record", "/checkups", "/export/everything.json", "/history?metric=weight_kg", "/history?metric=cigarettes",
            "/history?test_id=36", "/history?test_id=34", "/dashboard", "/lifestyle", "/profile"]:
    check(c9.get(url).status_code == 200, f"v3 GET {url}")


def rec(data, url="/record"):
    t = token(c9, url)
    return c9.post(url, data=dict({"csrf_token": t}, **data), follow_redirects=True).get_data(as_text=True)


# ---- health record: allergies
html = rec({"action": "add_allergy", "substance": "  Sulfa   drugs ", "severity": "MODERATE", "reaction": "hives"})
check("Allergy to Sulfa drugs added" in html, "allergy added with tidied name")
check("already in your allergies" in rec({"action": "add_allergy", "substance": "PENICILLIN", "severity": "MILD"}),
      "duplicate allergy refused (any case)")
check("Please type what you are allergic to" in rec({"action": "add_allergy", "substance": " ", "severity": "MILD"}),
      "empty allergy refused")
check("how severe" in rec({"action": "add_allergy", "substance": "Dust", "severity": "DEADLY"}), "bad allergy severity refused")
check(rec({"action": "bogus"}) and c9.post("/record", data={"csrf_token": token(c9, "/record"), "action": "bogus"}).status_code == 400,
      "unknown record action is 400")
# ---- conditions change the check-up plan
check("HbA1c for diabetes control" not in c9.get("/checkups").get_data(as_text=True), "no diabetes plan before condition")
html = rec({"action": "add_condition", "name": "Type 2 diabetes", "diagnosed_on": (today - timedelta(days=30)).isoformat()})
check("Type 2 diabetes added" in html, "condition added")
html = c9.get("/checkups").get_data(as_text=True)
check("HbA1c for diabetes control" in html and "Flu vaccine" in html, "diabetes adds HbA1c every 3 months and flu vaccine")
check("cannot be in the future" in rec({"action": "add_condition", "name": "X", "diagnosed_on": (today + timedelta(days=3)).isoformat()}),
      "future diagnosis date refused")
cid = find(sql("SELECT condition_id, name FROM conditions WHERE user_id=%s", (ruid,)), name="Type 2 diabetes")["condition_id"]
rec({"action": "toggle_condition", "id": str(cid)})
check(sql("SELECT is_active FROM conditions WHERE condition_id=%s", (cid,))[0]["is_active"] in (0, False), "condition marked resolved")
check("HbA1c for diabetes control" not in c9.get("/checkups").get_data(as_text=True), "resolved condition leaves the plan")
# another user cannot touch it
t = token(c5, "/record")
c5.post("/record", data={"csrf_token": t, "action": "delete_condition", "id": str(cid)})
check(sql("SELECT COUNT(*) n FROM conditions WHERE condition_id=%s", (cid,))[0]["n"] == 1, "cannot delete another user's condition")
rec({"action": "delete_condition", "id": str(cid)})
check(sql("SELECT COUNT(*) n FROM conditions WHERE condition_id=%s", (cid,))[0]["n"] == 0, "own condition deleted")
# ---- medicines
check("on or after the start date" in rec({"action": "add_medicine", "name": "Metformin", "kind": "MEDICINE",
                                           "start_date": (today - timedelta(days=5)).isoformat(),
                                           "end_date": (today - timedelta(days=9)).isoformat()}), "end before start refused")
check("Please type the medicine" in rec({"action": "add_medicine", "name": "", "kind": "MEDICINE"}), "medicine without name refused")
html = rec({"action": "add_medicine", "name": "Metformin", "dose": "500 mg", "how_often": "twice a day", "kind": "MEDICINE",
            "reason": "Diabetes", "start_date": (today - timedelta(days=20)).isoformat(), "end_date": (today + timedelta(days=60)).isoformat()})
check("Metformin added" in html, "medicine with a future end date added")
mid = find(sql("SELECT medication_id, name FROM medications WHERE user_id=%s", (ruid,)), name="Metformin")["medication_id"]
check("Metformin" in c9.get("/record").get_data(as_text=True).split('id="medicines"')[1], "current medicine on my record")
rec({"action": "stop_medicine", "id": str(mid)})
check(sql("SELECT end_date FROM medications WHERE medication_id=%s", (mid,))[0]["end_date"] == today, "stopped medicine ends today")
check(c9.get("/report").status_code == 404, "doctor report removed (8 Dec 2026)")
html = c9.get("/record").get_data(as_text=True)
check("Penicillin" in html and "Amlodipine" in html, "record shows allergy and medicine")
check("Framingham" in c9.get("/checkups").get_data(as_text=True), "check-ups page shows the heart risk")
check("Atorvastatin 10 mg started" in c9.get("/history?test_id=34").get_data(as_text=True), "LDL history shows the statin start")
check("Estimated GFR from your latest creatinine" in c9.get("/history?test_id=36").get_data(as_text=True), "creatinine history shows eGFR")
json_text = c9.get("/export/everything.json").get_data(as_text=True)
check("Penicillin" in json_text and "Amlodipine" in json_text, "the JSON copy has the allergy and the medicine")
# ---- heart risk inputs: Amlodipine counts as treated blood pressure; former smoker is not a current smoker
html = c9.get("/checkups").get_data(as_text=True)
check("Taking blood pressure medicine</td><td>yes" in html and "Smoking now</td><td>no" in html, "risk inputs read from record")
risk_before = re.search(r'class="risk-value">([\d.]+)%', html).group(1)
t = token(c9, "/profile")
prof_r = {"csrf_token": t, "action": "details", "name": "Ravi (demo)", "date_of_birth": sql("SELECT date_of_birth FROM users WHERE user_id=%s", (ruid,))[0]["date_of_birth"].isoformat(),
          "gender": "MALE", "activity_level": "Sedentary", "height_cm": "174", "weight_kg": "86", "smoking_status": "SOMETIMES", "blood_group": "O+"}
check("smoking status" in c9.post("/profile", data=prof_r).get_data(as_text=True), "bad smoking status refused")
check("blood group" in c9.post("/profile", data=dict(prof_r, smoking_status="", blood_group="Z+")).get_data(as_text=True), "bad blood group refused")
c9.post("/profile", data=dict(prof_r, smoking_status="CURRENT"))
risk_after = re.search(r'class="risk-value">([\d.]+)%', c9.get("/checkups").get_data(as_text=True)).group(1)
check(float(risk_after) > float(risk_before), f"smoking now raises heart risk ({risk_before}% -> {risk_after}%)")
c9.post("/profile", data=dict(prof_r, smoking_status="FORMER"))
# ---- check-ups marked as done
html = rec({"action": "done", "check_key": "dental", "done_on": today.isoformat(), "notes": "cleaning"}, "/checkups")
check("Marked as done" in html, "dental marked done")
check("must be after the date it was done" in rec({"action": "done", "check_key": "eyes", "done_on": today.isoformat(),
                                                   "next_due": today.isoformat()}, "/checkups"), "next date must be later")
check("Unknown check-up" in rec({"action": "done", "check_key": "evil", "done_on": today.isoformat()}, "/checkups"), "unknown check refused")
check("Marked as done" in rec({"action": "done", "check_key": "retest-40", "done_on": today.isoformat()}, "/checkups"), "retest key accepted")
check("Unknown check-up" in rec({"action": "done", "check_key": "retest-999", "done_on": today.isoformat()}, "/checkups"), "retest of unknown test refused")
nd = (today + timedelta(days=200)).isoformat()
rec({"action": "done", "check_key": "colorectal", "done_on": today.isoformat(), "next_due": nd}, "/checkups")
html = c9.get("/checkups").get_data(as_text=True)
check(html.count("Up to date") >= 2, "done checks show as up to date")
did = sql("SELECT checkup_id FROM checkups_done WHERE user_id=%s AND check_key='dental' AND done_on=%s", (ruid, today))[0]["checkup_id"]
t = token(c5, "/checkups")
c5.post("/checkups", data={"csrf_token": t, "action": "undo", "id": str(did)})
check(sql("SELECT COUNT(*) n FROM checkups_done WHERE checkup_id=%s", (did,))[0]["n"] == 1, "cannot remove another user's check-up")
rec({"action": "undo", "id": str(did)}, "/checkups")
check(sql("SELECT COUNT(*) n FROM checkups_done WHERE checkup_id=%s", (did,))[0]["n"] == 0, "own check-up removed")
# ---- borderline bands (Ravi's fasting glucose)
t = token(c9, "/health")
html = c9.post("/health", data={"csrf_token": t, "test_id": "5", "value": "112", "test_date": today.isoformat(), "remarks": ""},
               follow_redirects=True).get_data(as_text=True)
al = sql("SELECT severity, message FROM health_alerts WHERE user_id=%s AND test_id=5 AND is_resolved=0", (ruid,))
check(len(al) == 1 and al[0]["severity"] == "MEDIUM" and "prediabetes range" in al[0]["message"], "borderline glucose: MEDIUM alert with band")
check('class="badge BORDER"' in c9.get("/dashboard").get_data(as_text=True), "dashboard shows Borderline badge")
t = token(c9, "/health")
c9.post("/health", data={"csrf_token": t, "test_id": "5", "value": "140", "test_date": today.isoformat(), "remarks": "",
                         "confirmed": f"5|140.000|{today.isoformat()}"})
al = sql("SELECT severity, message FROM health_alerts WHERE user_id=%s AND test_id=5 AND is_resolved=0", (ruid,))
check(len(al) == 1 and al[0]["severity"] == "HIGH" and "diabetes range" in al[0]["message"], "glucose 140: HIGH alert, diabetes range")
check("In the diabetes range" in c9.get("/guidance").get_data(as_text=True), "guidance shows the band")
# ---- weight history and the daily log
t = token(c9, "/lifestyle")
html = c9.post("/lifestyle", data={"csrf_token": t, "mode": "add", "record_date": today.isoformat(), "weight_kg": "84.5",
                                   "cigarettes": "0", "alcohol_drinks": "1"}, follow_redirects=True).get_data(as_text=True)
check("profile weight and BMI now use this weight" in html, "newest logged weight updates the profile")
check(float(sql("SELECT weight_kg FROM users WHERE user_id=%s", (ruid,))[0]["weight_kg"]) == 84.5, "profile weight is 84.5")
html = c9.post("/lifestyle", data={"csrf_token": t, "mode": "add", "record_date": (today - timedelta(days=100)).isoformat(),
                                   "weight_kg": "95"}, follow_redirects=True).get_data(as_text=True)
check(float(sql("SELECT weight_kg FROM users WHERE user_id=%s", (ruid,))[0]["weight_kg"]) == 84.5, "back-dated weight leaves the profile alone")
check("must be between" in c9.post("/lifestyle", data={"csrf_token": t, "mode": "add", "record_date": today.isoformat(),
                                                       "weight_kg": "900"}).get_data(as_text=True), "impossible weight refused")
check("whole number" in c9.post("/lifestyle", data={"csrf_token": t, "mode": "add", "record_date": today.isoformat(),
                                                    "cigarettes": "2.5"}).get_data(as_text=True), "fractional cigarettes refused")
html = c9.get("/lifestyle").get_data(as_text=True)
check("Weight (kg)" in html and "Alcohol" in html, "extra columns appear once logged")
html = c9.get("/history?metric=weight_kg").get_data(as_text=True)
check("BMI 18.5–24.9" in html, "weight history uses the personal healthy range")
t = token(c9, "/profile")
c9.post("/profile", data=dict(prof_r, smoking_status="FORMER", weight_kg="83"))
check(float(sql("SELECT weight_kg FROM lifestyle_records WHERE user_id=%s AND record_date=%s", (ruid, today))[0]["weight_kg"]) == 83,
      "profile weight change goes into the weight history")
check(len(sql("SELECT 1 FROM lifestyle_records WHERE user_id=%s AND record_date=%s", (ruid, today))) == 1, "no duplicate day made")

# ==== read a lab report PDF (change 7)
import io  # noqa: E402
sys.path.insert(0, sp)
from make_sample_report import COLLECTED, SAMPLE_LINES, make_pdf  # noqa: E402


def upload(data, name="report.pdf", extra=None):
    t = token(c9, "/health/import")
    body = {"csrf_token": t, "report": (io.BytesIO(data), name)}
    body.update(extra or {})
    return c9.post("/health/import", data=body, content_type="multipart/form-data")


check(c9.get("/health/import").status_code == 200, "import page opens")
n_results = sql("SELECT COUNT(*) n FROM health_records WHERE user_id=%s", (ruid,))[0]["n"]
r = upload(make_pdf(SAMPLE_LINES), "sample report.pdf")
html = r.get_data(as_text=True)
check(r.status_code == 200 and "20 values were read from sample report.pdf" in html, "sample PDF: 20 values read")
check(f'value="{COLLECTED.isoformat()}"' in html, "collection date used as report date (not date of birth)")
check('value="101"' in html and "converted from 5.6 mmol/L" in html, "fasting glucose converted from mmol/L")
check('value="260000"' in html and 'value="11.2"' in html, "platelets from lakhs, BUN from urea")
check(sql("SELECT COUNT(*) n FROM health_records WHERE user_id=%s", (ruid,))[0]["n"] == n_results, "reading saves nothing")
filled = dict(re.findall(r'name="v-(\d+)"[^>]*value="([^"]+)"', html))
check(filled.get("7") == "11.4", "hemoglobin 11.4 filled in")
check(filled.get("36") == "0.7", "creatinine converted from µmol/L")
check(filled.get("34") == "128" and "24" not in filled.values(), "LDL is 128; VLDL 24 filled in nowhere")
check(len(filled) == 20, f"exactly 20 boxes filled ({len(filled)})")
check("VLDL" not in "".join(re.findall(r"<tr><td>[^<]+</td>", html.split("What was read")[1].split("</table>")[0])),
      "VLDL not read as LDL")
# saving the filled-in form goes through the normal lab report checks
fields = dict(re.findall(r'name="(v-\d+)"[^>]*value="([^"]+)"', html))
notes = dict(re.findall(r'name="(n-\d+)"[^>]*value="([^"]+)"', html))
t = token(c9, "/health/lab-report")
r = c9.post("/health/lab-report", data=dict({"csrf_token": t, "test_date": COLLECTED.isoformat(), "lab": "Sample Diagnostics"},
                                            **fields, **notes), follow_redirects=True)
html = r.get_data(as_text=True)
if "marked in yellow" in html:
    key = re.search(r'name="confirmed" value="([^"]+)"', html).group(1)
    html = c9.post("/health/lab-report", data=dict({"csrf_token": t, "test_date": COLLECTED.isoformat(), "lab": "Sample Diagnostics",
                                                    "confirmed": key}, **fields, **notes), follow_redirects=True).get_data(as_text=True)
saved = sql("SELECT test_id, value, remarks FROM health_records WHERE user_id=%s AND test_date=%s", (ruid, COLLECTED))
check(len(saved) == 20, f"all 20 read values saved after checking ({len(saved)})")
check(any(s["test_id"] == 5 and "converted from 5.6 mmol/L" in (s["remarks"] or "") for s in saved), "conversion note kept as the remark")
# pasted text, and the error cases
t = token(c9, "/health/import")
html = c9.post("/health/import", data={"csrf_token": t, "text": "SGPT 61 U/L\nTSH 5.9 uIU/mL\nCollected: 01/11/2026"}).get_data(as_text=True)
check("2 values were read from the text you pasted" in html and 'value="2026-11-01"' in html, "pasted text read with its date")
check("No sample date was found" in c9.post("/health/import", data={"csrf_token": t, "text": "SGPT 61 U/L"}).get_data(as_text=True),
      "missing date is pointed out")
check("Choose a PDF file, or paste" in c9.post("/health/import", data={"csrf_token": t}).get_data(as_text=True), "empty import refused")
check("not a PDF" in upload(b"just text", "notes.txt").get_data(as_text=True), "non-PDF file refused")
check("no text in it" in upload(make_pdf([])).get_data(as_text=True), "PDF without text (scan) explained")
check("No test results were recognised" in upload(make_pdf(["Dear patient, thank you for visiting."])).get_data(as_text=True),
      "PDF with no known tests explained")
check("could not be read" in upload(b"%PDF-1.4 broken").get_data(as_text=True), "broken PDF handled")
check(upload(b"%PDF-1.4\n" + b"0" * (7 * 1024 * 1024)).status_code == 413, "upload over 6 MB refused")
t = token(c9, "/lifestyle")
check(c9.post("/lifestyle", data={"csrf_token": t, "notes": "x" * (300 * 1024)}).status_code == 413, "other forms keep the 256 KB limit")
check(app.test_client().get("/health/import").status_code == 302, "import needs login")

# ==== online and reminders (change 8)
import glob, tempfile  # noqa: E402
import config as cfg  # noqa: E402
import mailer  # noqa: E402
import send_reminders  # noqa: E402
mailer.OUTBOX = tempfile.mkdtemp(prefix="hp_outbox_")     # never the real folder
mailer.is_configured = lambda: False                       # never a real mail server, whatever config.py says


def outbox():
    return sorted(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))


def mail_text(path):
    import email
    return email.message_from_bytes(open(path, "rb").read()).get_payload(decode=True).decode()


anon = app.test_client()
r = anon.get("/manifest.webmanifest")
man = __import__("json").loads(r.get_data(as_text=True))
check(r.mimetype == "application/manifest+json" and man["start_url"] == "/dashboard" and len(man["icons"]) == 3, "web app manifest")
check(all(anon.get(i["src"]).status_code == 200 and anon.get(i["src"]).mimetype == "image/png" for i in man["icons"]), "manifest icons exist")
check(anon.get("/static/icons/apple-touch-icon.png").status_code == 200, "apple touch icon")
r = anon.get("/sw.js")
check(r.status_code == 200 and "javascript" in r.mimetype and "never cached" in r.get_data(as_text=True), "service worker served at the root")
check(anon.get("/offline").status_code == 200, "offline page")
check("Ravi" not in c9.get("/offline").get_data(as_text=True), "offline page holds no personal data even when logged in")
r = anon.get("/healthz")
check(r.status_code == 200 and r.get_data(as_text=True) == "ok", "health check")
check('rel="manifest"' in c9.get("/dashboard").get_data(as_text=True), "pages link the manifest")
check("Strict-Transport-Security" not in anon.get("/login").headers, "no HSTS on plain http")
cfg.SECURE_COOKIES = True
check("Strict-Transport-Security" in anon.get("/login").headers, "HSTS when served over https")
cfg.SECURE_COOKIES = False
import wsgi  # noqa: E402,F401
check(wsgi.app is app, "wsgi entry point loads the app")


def email_form(**data):
    t = token(c9, "/profile")
    return c9.post("/profile", data=dict({"csrf_token": t, "action": "email"}, **data), follow_redirects=True).get_data(as_text=True)


check("valid email address" in email_form(email="not-an-email"), "bad email refused")
html = email_form(email="ravi.demo@example.com", reminders="1")
check("We sent a confirmation link to ravi.demo@example.com" in html and "outbox folder" in html, "confirmation email written to the outbox")
check(len(outbox()) == 1, "exactly one confirmation email")
link = re.search(r"https?://\S+/email/verify/\S+", mail_text(outbox()[-1])).group(0)
check("Not confirmed yet" in c9.get("/profile").get_data(as_text=True), "profile shows the email is unconfirmed")
check("a moment ago" in email_form(email="ravi.other@example.com", reminders="1"), "second link within 5 minutes refused")
path = "/" + link.split("/", 3)[3]
check("out of date" in anon.get(path).get_data(as_text=True), "link for an address that was changed is refused")
with app.app_context():
    dbm.execute("UPDATE users SET email_link_sent_at = NULL WHERE user_id = %s", (ruid,)); dbm.commit()
email_form(email="ravi.demo@example.com", reminders="1")
link = re.search(r"https?://\S+/email/verify/\S+", mail_text(outbox()[-1])).group(0)
path = "/" + link.split("/", 3)[3]
check("does not work" in anon.get(path[:-3] + "xyz").get_data(as_text=True), "tampered link refused")
check("Email confirmed" in anon.get(path).get_data(as_text=True), "link confirms the email without logging in")
u = sql("SELECT email_verified, reminders_enabled FROM users WHERE user_id=%s", (ruid,))[0]
check(bool(u["email_verified"]) and bool(u["reminders_enabled"]), "email confirmed and reminders on")
check("no unconfirmed email" in email_form(step="resend"), "no resend once confirmed")
# the weekly reminder
before = len(outbox())
send_reminders.main(["--dry-run", "--user", "demo_ravi"])
check(len(outbox()) == before + 1, "dry run writes one reminder")
body = mail_text(outbox()[-1])
check("overdue" in body and "/checkups" in body and "/reminders/stop/" in body, "reminder has counts and links")
check(not any(w in body for w in ("Uric", "Amlodipine", "Eye", "Dental", "Cholesterol", "Penicillin")), "reminder names no tests, check-ups or medicines")
check(sql("SELECT last_reminder_at FROM users WHERE user_id=%s", (ruid,))[0]["last_reminder_at"] is None, "dry run changes nothing")
send_reminders.main(["--user", "demo_ravi"])
check(len(outbox()) == before + 2 and sql("SELECT last_reminder_at FROM users WHERE user_id=%s", (ruid,))[0]["last_reminder_at"], "real run sends and records it")
send_reminders.main(["--user", "demo_ravi"])
check(len(outbox()) == before + 2, "no second reminder within a week")
send_reminders.main(["--user", "demo_ravi", "--force"])
check(len(outbox()) == before + 3, "--force ignores the weekly limit")
send_reminders.main([])
check(len(outbox()) == before + 3, "users without a confirmed email get nothing")
# stop link at the bottom of the email
stop = "/" + re.search(r"https?://\S+/reminders/stop/\S+", body).group(0).split("/", 3)[3]
r = anon.get(stop)
check(r.status_code == 200 and "Stop reminder emails?" in r.get_data(as_text=True), "stop link asks first")
check(bool(sql("SELECT reminders_enabled FROM users WHERE user_id=%s", (ruid,))[0]["reminders_enabled"]), "opening the link alone changes nothing")
t = re.search(r'name="csrf_token" value="([^"]+)"', r.get_data(as_text=True)).group(1)
check("Reminders stopped" in anon.post(stop, data={"csrf_token": t}).get_data(as_text=True), "stop confirmed")
check(not sql("SELECT reminders_enabled FROM users WHERE user_id=%s", (ruid,))[0]["reminders_enabled"], "reminders off")
check(anon.get("/reminders/stop/forged").status_code == 404, "forged stop link is 404")
check("Email removed" in email_form(email=""), "email can be removed")
check(sql("SELECT email FROM users WHERE user_id=%s", (ruid,))[0]["email"] is None, "email cleared")
__import__("shutil").rmtree(mailer.OUTBOX, ignore_errors=True)

# ==== MediLocker (version 4)
import locker_logic as LL  # noqa: E402
from datetime import datetime as DT  # noqa: E402
mailer.OUTBOX = tempfile.mkdtemp(prefix="hp_outbox_ml_")
asha = uid
r_locker = sql("SELECT locker_id FROM users WHERE user_id=%s", (ruid,))[0]["locker_id"]
check(r_locker and LL.verhoeff_ok(r_locker), "demo users have valid MediLocker numbers")


import twofactor  # noqa: E402
DEMO_SECRET = "DEMOCITYDEMOCITYDEMOCITYDEMOCITY"


def fresh_code(username, table="staff", secret=DEMO_SECRET):
    """The current authenticator code, after forgetting the last used one (codes work once)."""
    with app.app_context():
        dbm.execute(f"UPDATE {table} SET totp_last_step = NULL WHERE username = %s", (username,))
        dbm.commit()
    return twofactor.totp(secret)


def staff(user, pw="Demo1234", code="DEMOCITY", secret=DEMO_SECRET):
    cl = app.test_client()
    t = token(cl, "/hospital/login")
    r = cl.post("/hospital/login", data={"csrf_token": t, "hospital_code": code, "username": user, "password": pw})
    if r.status_code == 302 and r.headers["Location"].endswith("/hospital/login/code"):
        cl.post("/hospital/login/code", data={"csrf_token": token(cl, "/hospital/login/code"), "code": fresh_code(user, secret=secret)})
    return cl


def spost(cl, url, data, follow=True, page=None):
    t = token(cl, page or "/hospital")
    return cl.post(url, data=dict({"csrf_token": t}, **data), follow_redirects=follow)


desk, doc, nurse, hadmin = staff("demo_desk"), staff("demo_doctor"), staff("demo_nurse"), staff("demo_admin")
check(doc.get("/hospital").status_code == 200, "staff log in with the Hospital Code")
check(doc.get("/locker").status_code == 302 and doc.get("/dashboard").status_code == 302, "staff cannot open patient pages")
check(c9.get("/hospital").status_code == 302 and c9.get("/hospital/find").status_code == 302, "patients cannot open staff pages")
bad = app.test_client()
t = token(bad, "/hospital/login")
check("not correct" in bad.post("/hospital/login", data={"csrf_token": t, "hospital_code": "WRONG123", "username": "demo_doctor",
                                                          "password": "Demo1234"}).get_data(as_text=True), "wrong Hospital Code refused")
# locker page, card, ABHA
html = c9.get("/locker").get_data(as_text=True)
check(LL.format_locker(r_locker) in html and "<svg" in html, "locker page shows the number and QR code")
check("Penicillin" in c9.get("/locker/card?emergency=1").get_data(as_text=True) and
      "Penicillin" not in c9.get("/locker/card").get_data(as_text=True), "card shows allergies only when asked")
check("14 digits" in rec({"action": "abha", "abha": "123"}, "/locker"), "bad ABHA refused")
rec({"action": "abha", "abha": "91 1234 5678 9012"}, "/locker")
check(sql("SELECT abha_number FROM users WHERE user_id=%s", (ruid,))[0]["abha_number"] == "91123456789012", "ABHA saved")
# admin adds a staff member; temporary password must be changed
html = spost(hadmin, "/hospital/staff", {"action": "add", "username": "temp_nurse", "name": "Temp Nurse", "role": "NURSE"}).get_data(as_text=True)
temp_pw = re.search(r'id="temp-pw">([^<]+)<', html).group(1)
tn = staff("temp_nurse", temp_pw)
check(tn.get("/hospital").status_code == 302 and "/hospital/password" in tn.get("/hospital").headers["Location"], "temporary password must be changed first")
spost(tn, "/hospital/password", {"current_password": temp_pw, "new_password": "Nurse1234x", "confirm_password": "Nurse1234x"}, page="/hospital/password")
r = tn.get("/hospital")
check(r.status_code == 302 and r.headers["Location"].endswith("/hospital/two-step"), "new staff member must set up two-step sign-in")
check(tn.get("/hospital/find").status_code == 302, "no staff page works before two-step sign-in is set up")
spost(tn, "/hospital/two-step", {"action": "start"}, page="/hospital/two-step")
html = tn.get("/hospital/two-step").get_data(as_text=True)
tn_secret = re.search(r'id="setup-key">([^<]+)<', html).group(1).replace(" ", "")
check("<svg" in html and len(tn_secret) == 32, "two-step setup shows a QR code and the key")
check("not right" in spost(tn, "/hospital/two-step", {"action": "confirm", "code": "000000"}, page="/hospital/two-step").get_data(as_text=True),
      "a wrong first code does not turn it on")
html = spost(tn, "/hospital/two-step", {"action": "confirm", "code": twofactor.totp(tn_secret)}, page="/hospital/two-step").get_data(as_text=True)
tn_backup = re.findall(r"<li>([A-Z0-9]{5}-[A-Z0-9]{5})</li>", html)
check(len(tn_backup) == 10, "turning it on shows 10 backup codes")
check(fieldcrypt.is_encrypted(raw("SELECT totp_secret FROM staff WHERE username='temp_nurse'")[0]["totp_secret"]),
      "the authenticator secret is stored encrypted")
check(tn.get("/hospital").status_code == 200, "new staff member in after choosing a password and two-step sign-in")
# the next login needs the code
tn2 = app.test_client()
r = tn2.post("/hospital/login", data={"csrf_token": token(tn2, "/hospital/login"), "hospital_code": "DEMOCITY",
                                      "username": "temp_nurse", "password": "Nurse1234x"})
check(r.headers["Location"].endswith("/hospital/login/code"), "staff login asks for the code after the password")
check(tn2.get("/hospital").status_code == 302, "the password alone does not open the portal")
check("not right" in tn2.post("/hospital/login/code", data={"csrf_token": token(tn2, "/hospital/login/code"), "code": "123456"}).get_data(as_text=True),
      "wrong staff code refused")
tn2.post("/hospital/login/code", data={"csrf_token": token(tn2, "/hospital/login/code"), "code": tn_backup[0]})
check(tn2.get("/hospital").status_code == 200, "a backup code works")
tn3 = app.test_client()
tn3.post("/hospital/login", data={"csrf_token": token(tn3, "/hospital/login"), "hospital_code": "DEMOCITY",
                                  "username": "temp_nurse", "password": "Nurse1234x"})
tn3.post("/hospital/login/code", data={"csrf_token": token(tn3, "/hospital/login/code"), "code": tn_backup[0]})
check(tn3.get("/hospital").status_code == 302, "a backup code works only once")
# admin resets a lost phone
tid = sql("SELECT staff_id FROM staff WHERE username='temp_nurse'")[0]["staff_id"]
spost(hadmin, "/hospital/staff", {"action": "reset_2fa", "id": str(tid)}, page="/hospital/staff")
check(not raw("SELECT totp_secret FROM staff WHERE staff_id=%s", (tid,))[0]["totp_secret"], "admin can reset a staff member's two-step sign-in")
check(tn2.get("/hospital").headers.get("Location", "").endswith("/hospital/two-step"), "after a reset they must set it up again")
check(spost(desk, "/hospital/staff", {"action": "add", "username": "x1", "name": "X", "role": "DESK"}).status_code == 403, "only admins add staff")
for i in range(5):
    staff("temp_nurse", "wrong" + str(i))
t = token(bad, "/hospital/login")
check("Too many failed attempts" in bad.post("/hospital/login", data={"csrf_token": t, "hospital_code": "DEMOCITY", "username": "temp_nurse",
                                                                       "password": "Nurse1234x"}).get_data(as_text=True), "staff locked after 5 wrong passwords")
# find a patient
wrong = r_locker[:-1] + str((int(r_locker[-1]) + 1) % 10)
check("typing mistake" in spost(desk, "/hospital/find", {"locker": wrong}).get_data(as_text=True), "mistyped number caught by the check digit")
html = spost(desk, "/hospital/find", {"locker": LL.format_locker(r_locker)}).get_data(as_text=True)
check("R***" in html and "Ravi" not in html and "Penicillin" not in html, "desk sees only a masked identity before approval")
# request -> patient approves in the app -> scoped view and access log
r = spost(desk, "/hospital/request", {"locker": r_locker, "purpose": "consultation", "sections": ["labs", "bogus"], "hours": "24"}, follow=False)
req1 = int(r.headers["Location"].rsplit("/", 1)[1])
row = sql("SELECT status, scopes FROM access_requests WHERE request_id=%s", (req1,))[0]
check(row["status"] == "PENDING" and row["scopes"] == "summary,labs", "request saved: pending, summary + labs only")
check(desk.get(f"/hospital/patient/{req1}").status_code == 403, "desk staff can never view a record")
check(doc.get(f"/hospital/patient/{req1}").status_code == 302, "nothing opens before approval")
check("is asking to see" in c9.get("/dashboard").get_data(as_text=True), "patient sees the request banner")
check("for <b>Ravi (demo)</b>" in c5.get("/locker").get_data(as_text=True), "guardian (Asha) sees her father's request")
html = rec({"action": "approve", "id": str(req1)}, "/locker")
check("Approved" in html and sql("SELECT status, decided_via FROM access_requests WHERE request_id=%s", (req1,))[0]["decided_via"] == "APP", "patient approves in the app")
html = doc.get(f"/hospital/patient/{req1}").get_data(as_text=True)
check("Penicillin" in html and "Amlodipine" in html and "Ravi (demo)" in html, "doctor sees the emergency summary after approval")
check("Fasting Blood Glucose" in doc.get(f"/hospital/patient/{req1}?section=labs").get_data(as_text=True), "approved lab results visible")
html = doc.get(f"/hospital/patient/{req1}?section=lifestyle").get_data(as_text=True)
check("Blood group" in html and "Steps" not in html, "a section that was not approved falls back to the summary")
check(nurse.get(f"/hospital/patient/{req1}").status_code == 200, "nurse can view too")
log = sql("SELECT section FROM access_log WHERE request_id=%s ORDER BY log_id", (req1,))
check([l["section"] for l in log] == ["summary", "labs", "summary", "summary"], "every view written to the access log")
# another hospital cannot use this grant
with app.app_context():
    from medilocker import create_hospital
    from werkzeug.security import generate_password_hash as gph
    h2, _, _ = create_hospital("Other Hospital", "Mysuru", "o_admin", "Other Admin", code="OTHERHSP", admin_password="Other1234")
    dbm.insert("""INSERT INTO staff (hospital_id, username, name, role, password_hash, must_change_password, totp_secret)
                  VALUES (%s, 'o_doc', 'Other Doc', 'DOCTOR', %s, FALSE, %s)""", (h2, gph("Other1234"), fieldcrypt.enc(DEMO_SECRET)))
    o_doc_id = dbm.query("SELECT staff_id FROM staff WHERE username = 'o_doc'")[0]["staff_id"]
    dbm.commit()
odoc = staff("o_doc", "Other1234", "OTHERHSP")
r = odoc.get("/hospital/find")
check(r.status_code == 302 and r.headers["Location"].endswith("/hospital/terms"), "a hospital can't use MediLocker before its admin accepts the terms")
check("has not accepted these terms" in odoc.get("/hospital/terms").get_data(as_text=True), "staff are told their admin must accept")
check(spost(odoc, "/hospital/terms", {"accept": "yes"}, page="/hospital/terms").status_code == 403, "only an admin can accept the terms")
oadm = staff("o_admin", "Other1234", "OTHERHSP")
with app.app_context():   # the new admin's first login: own password and two-step sign-in, done here directly
    dbm.execute("UPDATE staff SET must_change_password = FALSE, totp_secret = %s WHERE username = 'o_admin'", (fieldcrypt.enc(DEMO_SECRET),))
    dbm.commit()
check("Tick the box" in spost(oadm, "/hospital/terms", {}, page="/hospital/terms").get_data(as_text=True), "accepting needs the tick")
spost(oadm, "/hospital/terms", {"accept": "yes"}, page="/hospital/terms")
check(sql("SELECT terms_version FROM hospital_terms WHERE hospital_id=%s", (h2,))[0]["terms_version"] == 1, "the admin's acceptance is recorded")
check(odoc.get("/hospital/find").status_code == 200, "then staff can use MediLocker")
check(odoc.get(f"/hospital/patient/{req1}").status_code == 404 and odoc.get(f"/hospital/requests/{req1}").status_code == 404,
      "another hospital cannot see this request or record")
# in-person history with provenance, verification, sealed visit record
html = spost(nurse, f"/hospital/patient/{req1}/history", {"reporter_type": "GUARDIAN", "guardian_id": str(asha), "category": "symptoms",
                                                           "text": "Dizzy when standing up for two days."}, page=f"/hospital/patient/{req1}").get_data(as_text=True)
check("told by Asha (demo)" in html, "nurse records what the guardian said")
e = sql("SELECT entry_id, reporter_name, relationship FROM reported_history WHERE patient_id=%s ORDER BY entry_id DESC LIMIT 1", (ruid,))[0]
check(e["reporter_name"] == "Asha (demo)" and e["relationship"] == "Daughter", "who said it and their relationship are kept")
check("Write down what was said" in spost(nurse, f"/hospital/patient/{req1}/history", {"reporter_type": "PATIENT", "category": "symptoms", "text": ""},
                                          page=f"/hospital/patient/{req1}").get_data(as_text=True), "empty history refused")
check(spost(nurse, f"/hospital/patient/{req1}/history/{e['entry_id']}/verify", {}, page=f"/hospital/patient/{req1}").status_code == 403, "nurses cannot verify")
spost(doc, f"/hospital/patient/{req1}/history/{e['entry_id']}/verify", {}, page=f"/hospital/patient/{req1}")
check(sql("SELECT verified_by_staff_id FROM reported_history WHERE entry_id=%s", (e["entry_id"],))[0]["verified_by_staff_id"] is not None, "doctor verifies")
check("follow-up must be on or after" in spost(doc, f"/hospital/patient/{req1}/visit", {"visit_date": today.isoformat(), "diagnosis": "Vertigo",
      "follow_up": (today - timedelta(days=1)).isoformat()}, page=f"/hospital/patient/{req1}").get_data(as_text=True), "follow-up before visit refused")
spost(doc, f"/hospital/patient/{req1}/visit", {"visit_date": today.isoformat(), "diagnosis": "Postural dizziness, BP medicine review",
                                                "treatment": "Reduce Amlodipine to 2.5 mg.", "follow_up": (today + timedelta(days=14)).isoformat()},
      page=f"/hospital/patient/{req1}")
check(spost(nurse, f"/hospital/patient/{req1}/visit", {"visit_date": today.isoformat(), "diagnosis": "x"}, page=f"/hospital/patient/{req1}").status_code == 403,
      "only doctors add visit records")
html = c9.get("/locker").get_data(as_text=True)
check("Postural dizziness" in html and "Signed by the hospital" in html, "signed visit record appears in the patient's locker")
check("viewed the lab results" in html and "added a visit record" in html, "patient reads who looked at what")
vid = find(sql("SELECT visit_id, diagnosis FROM visit_records WHERE patient_id=%s", (ruid,)),
           diagnosis=lambda d: d.startswith("Postural"))["visit_id"]
with app.app_context():
    dbm.execute("UPDATE visit_records SET treatment = 'Stop all medicines' WHERE visit_id = %s", (vid,)); dbm.commit()
check("Changed after signing!" in c9.get("/locker").get_data(as_text=True), "a database edit of a signed record shows")
# revoke ends access at once
rec({"action": "revoke", "id": str(req1)}, "/locker")
check(doc.get(f"/hospital/patient/{req1}").status_code == 302, "revoked access closes immediately")
# emailed code path
with app.app_context():
    dbm.execute("UPDATE users SET email='ravi.demo@example.com', email_verified=1 WHERE user_id=%s", (ruid,)); dbm.commit()
r = spost(desk, "/hospital/request", {"locker": r_locker, "purpose": "lab", "hours": "2"}, follow=False)
req2 = int(r.headers["Location"].rsplit("/", 1)[1])
mails = sorted(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))
code = re.search(r"MediLocker code (\d{6})", open(mails[-1], encoding="utf-8", errors="replace").read()).group(1)
wrong_code = f"{(int(code) + 1) % 1000000:06d}"
html = spost(desk, f"/hospital/requests/{req2}/code", {"code": wrong_code}, page=f"/hospital/requests/{req2}").get_data(as_text=True)
check("4 tries left" in html, "wrong code counted")
spost(desk, f"/hospital/requests/{req2}/code", {"code": code}, page=f"/hospital/requests/{req2}")
row = sql("SELECT status, decided_via FROM access_requests WHERE request_id=%s", (req2,))[0]
check(row["status"] == "APPROVED" and row["decided_via"] == "CODE", "the emailed code opens access")
r = spost(desk, "/hospital/request", {"locker": r_locker, "purpose": "lab", "hours": "2"}, follow=False)
req3 = int(r.headers["Location"].rsplit("/", 1)[1])
code3 = re.search(r"MediLocker code (\d{6})", open(sorted(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))[-1], encoding="utf-8", errors="replace").read()).group(1)
for i in range(5):
    spost(desk, f"/hospital/requests/{req3}/code", {"code": f"{(int(code3) + 1 + i) % 1000000:06d}"}, page=f"/hospital/requests/{req3}")
check(sql("SELECT status FROM access_requests WHERE request_id=%s", (req3,))[0]["status"] == "BLOCKED", "5 wrong codes block the request")
spost(desk, f"/hospital/requests/{req3}/code", {"code": code3}, page=f"/hospital/requests/{req3}")
check(sql("SELECT status FROM access_requests WHERE request_id=%s", (req3,))[0]["status"] == "BLOCKED", "the right code no longer works once blocked")
# expiry, refusal, guardian approval
r = spost(desk, "/hospital/request", {"locker": r_locker, "purpose": "consultation", "hours": "2"}, follow=False)
req4 = int(r.headers["Location"].rsplit("/", 1)[1])
with app.app_context():
    dbm.execute("UPDATE access_requests SET created_at = %s WHERE request_id = %s", (DT.now() - timedelta(minutes=16), req4)); dbm.commit()
check("no longer waiting" in rec({"action": "approve", "id": str(req4)}, "/locker"), "a request expires after 15 minutes")
r = spost(desk, "/hospital/request", {"locker": r_locker, "purpose": "consultation", "hours": "2"}, follow=False)
req5 = int(r.headers["Location"].rsplit("/", 1)[1])
rec({"action": "deny", "id": str(req5)}, "/locker")
check(sql("SELECT status FROM access_requests WHERE request_id=%s", (req5,))[0]["status"] == "DENIED", "patient refuses")
r = spost(desk, "/hospital/request", {"locker": r_locker, "purpose": "admission", "hours": "168"}, follow=False)
req6 = int(r.headers["Location"].rsplit("/", 1)[1])
t = token(c5, "/locker")
c5.post("/locker", data={"csrf_token": t, "action": "approve", "id": str(req6)})
row = sql("SELECT status, decided_by_user_id FROM access_requests WHERE request_id=%s", (req6,))[0]
check(row["status"] == "APPROVED" and row["decided_by_user_id"] == asha, "guardian approves for the patient")
c6g = app.test_client(); login(c6g, "newuser_x")    # nobody: just a logged-out client
check(c6g.get("/locker").status_code == 302, "locker needs login")
# a stranger cannot answer someone else's request
r = spost(desk, "/hospital/request", {"locker": r_locker, "purpose": "consultation", "hours": "2"}, follow=False)
req7 = int(r.headers["Location"].rsplit("/", 1)[1])
with app.app_context():
    dbm.execute("DELETE FROM guardian_links WHERE patient_id=%s", (ruid,)); dbm.commit()
t = token(c5, "/locker")
c5.post("/locker", data={"csrf_token": t, "action": "approve", "id": str(req7)})
check(sql("SELECT status FROM access_requests WHERE request_id=%s", (req7,))[0]["status"] == "PENDING", "someone who is not a guardian cannot approve")
# guardian invitations
a_locker = sql("SELECT locker_id FROM users WHERE user_id=%s", (asha,))[0]["locker_id"]
check("own number" in rec({"action": "invite", "locker": r_locker, "relationship": "Son"}, "/locker"), "cannot invite yourself")
check("typing mistake" in rec({"action": "invite", "locker": a_locker[:-1] + str((int(a_locker[-1]) + 1) % 10), "relationship": "Daughter"}, "/locker"),
      "mistyped guardian number caught")
check("Invitation sent" in rec({"action": "invite", "locker": a_locker, "relationship": "Daughter"}, "/locker"), "patient invites a guardian")
link = sql("SELECT link_id, status FROM guardian_links WHERE patient_id=%s AND guardian_user_id=%s", (ruid, asha))[0]
check(link["status"] == "PENDING", "invitation waits for acceptance")
t = token(c5, "/locker")
c5.post("/locker", data={"csrf_token": t, "action": "accept_link", "id": str(link["link_id"])})
check(sql("SELECT status FROM guardian_links WHERE link_id=%s", (link["link_id"],))[0]["status"] == "ACTIVE", "guardian accepts")
check("already on your list" in rec({"action": "invite", "locker": a_locker, "relationship": "Daughter"}, "/locker"), "no duplicate guardian")
# lookup throttle
for i in range(10):
    while True:
        n = LL.new_locker_id()
        if not sql("SELECT 1 FROM users WHERE locker_id=%s", (n,)):
            break
    spost(nurse, "/hospital/find", {"locker": n})
check("Lookups are paused" in spost(nurse, "/hospital/find", {"locker": r_locker}).get_data(as_text=True), "number guessing is throttled")
with app.app_context():
    did = sql("SELECT staff_id FROM staff WHERE username='demo_desk'")[0]["staff_id"]
    for i in range(30):
        dbm.insert("INSERT INTO access_requests (patient_id, hospital_id, staff_id, purpose, scopes, hours, status, created_at) "
                   "SELECT %s, hospital_id, staff_id, 'other', 'summary', 2, 'DENIED', %s FROM staff WHERE staff_id=%s", (ruid, DT.now(), did))
    dbm.commit()
check("in the last hour" in spost(desk, "/hospital/request", {"locker": r_locker, "purpose": "other", "hours": "2"}).get_data(as_text=True),
      "at most 30 requests per staff member per hour")
# break-glass
check(desk.get("/hospital/emergency").status_code == 403 and hadmin.get("/hospital/emergency").status_code == 403, "only doctors start break-glass")
eg = {"locker": r_locker, "reason": "Unconscious after a road accident, no family present.", "second_username": "demo_nurse", "second_password": "Demo1234",
      "second_code": fresh_code("demo_nurse")}
check("at least 20 characters" in spost(doc, "/hospital/emergency", dict(eg, reason="urgent")).get_data(as_text=True), "reason required")
check("second person" in spost(doc, "/hospital/emergency", dict(eg, second_username="demo_doctor")).get_data(as_text=True), "cannot confirm yourself")
check("second person" in spost(doc, "/hospital/emergency", dict(eg, second_username="demo_desk")).get_data(as_text=True), "desk staff cannot confirm")
check("second person" in spost(doc, "/hospital/emergency", dict(eg, second_password="nope")).get_data(as_text=True), "wrong second password refused")
check("second person" in spost(doc, "/hospital/emergency", dict(eg, second_code="000000")).get_data(as_text=True),
      "break-glass refused without the second person's authenticator code")
check("second person" in spost(doc, "/hospital/emergency", dict(eg, second_code="")).get_data(as_text=True), "and with no code")
eg["second_code"] = fresh_code("demo_nurse")
before = len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))
r = spost(doc, "/hospital/emergency", eg, follow=False)
reqe = int(r.headers["Location"].rsplit("/", 1)[1].split("?")[0])
row = sql("SELECT kind, status, scopes, confirmed_by_staff_id FROM access_requests WHERE request_id=%s", (reqe,))[0]
check(row["kind"] == "EMERGENCY" and row["status"] == "APPROVED" and row["scopes"] == "summary" and row["confirmed_by_staff_id"], "break-glass opens the summary only")
html = doc.get(f"/hospital/patient/{reqe}?section=labs").get_data(as_text=True)
check("Blood group" in html and "Fasting Blood Glucose" not in html, "no lab results through break-glass")
check(len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml"))) == before + 1, "patient emailed about emergency access")
check("Emergency access:" in c9.get("/dashboard").get_data(as_text=True) and "Emergency access:" in c5.get("/dashboard").get_data(as_text=True),
      "patient and guardian see the emergency banner")
html = hadmin.get("/hospital/reviews").get_data(as_text=True)
check("Unconscious after a road accident" in html and "Mark reviewed" in html, "admin sees it for review")
spost(hadmin, "/hospital/reviews", {"id": str(reqe), "note": "Justified"}, page="/hospital/reviews")
check(sql("SELECT review_note FROM access_requests WHERE request_id=%s", (reqe,))[0]["review_note"] == "Justified", "admin marks it reviewed")
# staff idle logout
with nurse.session_transaction() as s:
    s["staff_seen"] = s["staff_seen"] - 31 * 60
check("without activity" in nurse.get("/hospital", follow_redirects=True).get_data(as_text=True), "staff logged out after 30 idle minutes")
__import__("shutil").rmtree(mailer.OUTBOX, ignore_errors=True)

# ---- register edge cases
c6 = app.test_client()
t = token(c6, "/register")
base = {"csrf_token": t, "username": "newuser", "name": "  New   User ", "password": "abcd1234", "confirm_password": "abcd1234",
        "date_of_birth": "1990-01-01", "gender": "FEMALE", "activity_level": "Moderate", "height_cm": "", "weight_kg": "", "consent": "yes"}
check("already taken" in c6.post("/register", data=dict(base, username="DEMO_ASHA")).get_data(as_text=True), "duplicate username (any case)")
check("do not match" in c6.post("/register", data=dict(base, confirm_password="x")).get_data(as_text=True), "password mismatch")
check("activity level" in c6.post("/register", data=dict(base, activity_level="Extreme")).get_data(as_text=True), "bad activity refused")
r = c6.post("/register", data=base, follow_redirects=True)
check("Save your recovery code" in r.get_data(as_text=True), "register shows recovery code")
check(sql("SELECT name FROM users WHERE username='newuser'")[0]["name"] == "New User", "name whitespace tidied")

# ---- delete account
c7 = app.test_client()
login(c7, "newuser", "abcd1234")
t = token(c7, "/profile")
check("Type DELETE" in c7.post("/profile", data={"csrf_token": t, "action": "delete", "current_password": "abcd1234",
                                                  "confirm_text": "no"}).get_data(as_text=True), "delete needs typed DELETE")
nuid = sql("SELECT user_id FROM users WHERE username='newuser'")[0]["user_id"]
t2 = token(c7, "/record")
c7.post("/record", data={"csrf_token": t2, "action": "add_allergy", "substance": "Latex", "severity": "MILD"})
c7.post("/record", data={"csrf_token": t2, "action": "add_condition", "name": "Asthma"})
c7.post("/record", data={"csrf_token": t2, "action": "add_medicine", "name": "Salbutamol", "kind": "MEDICINE"})
c7.post("/checkups", data={"csrf_token": t2, "action": "done", "check_key": "dental", "done_on": today.isoformat()})
c7.post("/locker", data={"csrf_token": t2, "action": "invite", "locker": r_locker, "relationship": "Friend"})
check(len(sql("SELECT 1 FROM guardian_links WHERE patient_id=%s", (nuid,))) == 1, "new user invited a guardian")
check(c7.get("/checkups").status_code == 200 and "Heart and stroke risk" in c7.get("/checkups").get_data(as_text=True),
      "new user with no results sees check-ups")
c7.post("/profile", data={"csrf_token": t, "action": "delete", "current_password": "abcd1234", "confirm_text": "delete"})
check(not sql("SELECT 1 FROM users WHERE username='newuser'"), "account deleted")
check(all(not sql(f"SELECT 1 FROM {tb} WHERE user_id=%s", (nuid,)) for tb in ("allergies", "conditions", "medications", "checkups_done")),
      "account delete removes record and check-ups")
check(not sql("SELECT 1 FROM guardian_links WHERE patient_id=%s OR guardian_user_id=%s", (nuid, nuid)), "account delete removes guardian links")

# ====================================================================== version 4.1: safe to host
# ---- encryption at rest (as Ravi: allergic to Penicillin)
cr = app.test_client()
login(cr, "demo_ravi")
stored = raw("SELECT substance, reaction FROM allergies WHERE user_id=%s", (ruid,))
check(stored and all(fieldcrypt.is_encrypted(r["substance"]) for r in stored), "allergy names are encrypted in the database")
check(all(r["reaction"] is None or fieldcrypt.is_encrypted(r["reaction"]) for r in stored), "allergy reactions are encrypted")
for tb, col in (("conditions", "name"), ("medications", "name"), ("medications", "dose"), ("checkups_done", "notes")):
    vals = [r[col] for r in raw(f"SELECT {col} FROM {tb} WHERE user_id=%s AND {col} IS NOT NULL", (ruid,))]
    check(vals and all(fieldcrypt.is_encrypted(v) for v in vals), f"{tb}.{col} is encrypted")
vals = [r["remarks"] for r in raw("SELECT remarks FROM health_records WHERE remarks IS NOT NULL")]
check(vals and all(fieldcrypt.is_encrypted(v) for v in vals), "lab remarks are encrypted")
v = raw("SELECT diagnosis, treatment, notes FROM visit_records WHERE patient_id=%s", (ruid,))
check(v and all(fieldcrypt.is_encrypted(x["diagnosis"]) for x in v), "visit records are encrypted")  # one treatment was changed by hand above
h = raw("SELECT reporter_name, text FROM reported_history")
check(h and all(fieldcrypt.is_encrypted(x["text"]) and fieldcrypt.is_encrypted(x["reporter_name"]) for x in h), "reported history is encrypted")
check(all(fieldcrypt.is_encrypted(x["purpose_note"]) for x in raw("SELECT purpose_note FROM access_requests WHERE purpose_note IS NOT NULL")),
      "request notes are encrypted")
check(all(fieldcrypt.is_encrypted(x["reason"]) for x in raw("SELECT reason FROM access_requests WHERE reason IS NOT NULL")),
      "break-glass reasons are encrypted")
abha = raw("SELECT abha_number FROM users WHERE abha_number IS NOT NULL")
check(abha and all(fieldcrypt.is_encrypted(x["abha_number"]) for x in abha), "ABHA numbers are encrypted")
html = cr.get("/record").get_data(as_text=True)
check("Penicillin" in html and "enc1:" not in html, "the record page shows the decrypted text")
check("Penicillin" in cr.get("/export/everything.json").get_data(as_text=True), "the JSON copy is decrypted")
check(all(r["substance_key"] and len(r["substance_key"]) == 64 for r in raw("SELECT substance_key FROM allergies")),
      "every allergy has its duplicate fingerprint")
# a value changed directly in the database is shown as unreadable, not as wrong data
aid = raw("SELECT allergy_id, reaction FROM allergies WHERE user_id=%s AND reaction IS NOT NULL", (ruid,))[0]
with app.app_context():
    bad = aid["reaction"][:-6] + ("AAAAAA" if not aid["reaction"].endswith("AAAAAA") else "BBBBBB")
    dbm.execute("UPDATE allergies SET reaction=%s WHERE allergy_id=%s", (bad, aid["allergy_id"]))
    dbm.commit()
check("unreadable" in cr.get("/record").get_data(as_text=True), "tampered ciphertext shows as unreadable")
with app.app_context():
    dbm.execute("UPDATE allergies SET reaction=%s WHERE allergy_id=%s", (aid["reaction"], aid["allergy_id"]))
    dbm.commit()
# encrypt_data.py: plain text from before 4.1 gets encrypted, then --check is clean
sys.path.insert(0, project)
import encrypt_data  # noqa: E402
with app.app_context():
    dbm.execute("UPDATE conditions SET notes='typed before version 4.1' WHERE user_id=%s", (ruid,))
    dbm.execute("UPDATE allergies SET substance_key=NULL WHERE user_id=%s", (ruid,))
    dbm.commit()
check(encrypt_data.main(["--check"]) == 1, "encrypt_data --check finds plain text")
check(encrypt_data.main([]) == 0 and encrypt_data.main(["--check"]) == 0, "encrypt_data encrypts it; --check is then clean")
check(all(fieldcrypt.is_encrypted(r["notes"]) for r in raw("SELECT notes FROM conditions WHERE user_id=%s", (ruid,))),
      "old plain notes are now encrypted")
check("typed before version 4.1" in cr.get("/record").get_data(as_text=True), "and still read back correctly")

# ---- two-step sign-in for patients
mailer.OUTBOX = tempfile.mkdtemp(prefix="hp_outbox_41_")
cp = app.test_client()
t = token(cp, "/register")
cp.post("/register", data={"csrf_token": t, "username": "twostep", "name": "Tara Step", "password": "Step1234x",
                           "confirm_password": "Step1234x", "date_of_birth": "1985-05-05", "gender": "FEMALE",
                           "activity_level": "Light", "height_cm": "", "weight_kg": "", "consent": "yes"})
login(cp, "twostep", "Step1234x")
check("Set up two-step sign-in" in cp.get("/profile").get_data(as_text=True), "profile offers two-step sign-in")


def ppost(cl, url, data, follow=True):
    return cl.post(url, data=dict({"csrf_token": token(cl, url)}, **data), follow_redirects=follow)


ppost(cp, "/account/two-step", {"action": "start"})
html = cp.get("/account/two-step").get_data(as_text=True)
p_secret = re.search(r'id="setup-key">([^<]+)<', html).group(1).replace(" ", "")
html = ppost(cp, "/account/two-step", {"action": "confirm", "code": twofactor.totp(p_secret)}).get_data(as_text=True)
p_backup = re.findall(r"<li>([A-Z0-9]{5}-[A-Z0-9]{5})</li>", html)
check(len(p_backup) == 10 and "is on" in html, "patient turns on two-step sign-in and gets backup codes")
cp.post("/logout", data={"csrf_token": token(cp, "/dashboard")})


def start_login(user="twostep", pw="Step1234x"):
    cl = app.test_client()
    r = cl.post("/login", data={"csrf_token": token(cl, "/login"), "username": user, "password": pw})
    return cl, r


cq, r = start_login()
check(r.headers["Location"].endswith("/login/code"), "login asks for the code after the password")
check(cq.get("/dashboard").status_code == 302 and cq.get("/locker").status_code == 302, "the password alone opens nothing")
code_now = fresh_code("twostep", "users", p_secret)
ppost(cq, "/login/code", {"code": code_now})
check(cq.get("/dashboard").status_code == 200, "the right code finishes the login")
cq2, _ = start_login()
check("not right" in ppost(cq2, "/login/code", {"code": code_now}).get_data(as_text=True), "the same code can't be used twice")
for i in range(4):
    ppost(cq2, "/login/code", {"code": "00000" + str(i)})
check("Too many failed attempts" in ppost(cq2, "/login/code", {"code": twofactor.totp(p_secret)}).get_data(as_text=True)
      or "Too many failed attempts" in cq2.get("/login/code").get_data(as_text=True), "5 wrong codes lock the account")
with app.app_context():
    dbm.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE username = 'twostep'")
    dbm.commit()
cq3, _ = start_login()
ppost(cq3, "/login/code", {"code": p_backup[0].lower()})
check(cq3.get("/dashboard").status_code == 200, "a backup code works (any case)")
cq4, _ = start_login()
check("not right" in ppost(cq4, "/login/code", {"code": p_backup[0]}).get_data(as_text=True), "a backup code works only once")
# the ticket between the two steps expires
with cq4.session_transaction() as sess:
    sess["login_2fa"] = dict(sess["login_2fa"], until="2000-01-01T00:00:00")
check(cq4.get("/login/code").status_code == 302, "the half-finished sign-in expires")
# a forged ticket for another account does nothing
with cq4.session_transaction() as sess:
    sess["login_2fa"] = {"id": ruid, "mark": "x" * 16, "until": "2999-01-01T00:00:00"}
check(cq4.get("/login/code").status_code == 302, "a forged ticket is refused")
# email fallback (only with a confirmed email)
cq5, _ = start_login()
check("Email me a code" not in cq5.get("/login/code").get_data(as_text=True), "no email option without a confirmed email")
with app.app_context():
    dbm.execute("UPDATE users SET email = 'tara@example.com', email_verified = TRUE WHERE username = 'twostep'")
    dbm.commit()
check("Email me a code" in cq5.get("/login/code").get_data(as_text=True), "email option once the email is confirmed")
html = ppost(cq5, "/login/code", {"action": "email"}).get_data(as_text=True)
check("ta***@example.com" in html, "it says where the code went (masked)")
check("less than a minute" in ppost(cq5, "/login/code", {"action": "email"}).get_data(as_text=True), "no second email within a minute")
mail = open(sorted(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))[-1], encoding="utf-8").read()
ecode = re.search(r"sign-in code: (\d{6})", mail).group(1)
check(fieldcrypt.is_encrypted(ecode) is False and ecode not in str(raw("SELECT login_code_hash FROM users WHERE username='twostep'")),
      "only a keyed hash of the emailed code is stored")
ppost(cq5, "/login/code", {"code": ecode})
check(cq5.get("/dashboard").status_code == 200, "the emailed code finishes the login")
# turning it off needs the password and a code
check("not correct" in ppost(cq5, "/account/two-step", {"action": "off", "current_password": "nope", "code": fresh_code("twostep", "users", p_secret)}).get_data(as_text=True),
      "turning off needs the password")
ppost(cq5, "/account/two-step", {"action": "off", "current_password": "Step1234x", "code": fresh_code("twostep", "users", p_secret)})
check(not raw("SELECT totp_secret FROM users WHERE username='twostep'")[0]["totp_secret"], "two-step sign-in turned off")
cq6, r = start_login()
check(r.headers["Location"].endswith("/dashboard"), "then the password alone logs in again")

# ---- DPDP: privacy notice and consent
pub = app.test_client()
html = pub.get("/privacy").get_data(as_text=True)
check(pub.get("/privacy").status_code == 200 and "Data Protection Board" in html and "grievance" in html.lower(), "privacy notice is public")
creg = app.test_client()
regdata = {"csrf_token": token(creg, "/register"), "username": "noconsent", "name": "No Consent", "password": "abcd1234x",
           "confirm_password": "abcd1234x", "date_of_birth": "1990-01-01", "gender": "MALE", "activity_level": "Light",
           "height_cm": "", "weight_kg": ""}
check("tick the box" in creg.post("/register", data=regdata).get_data(as_text=True) and not sql("SELECT 1 FROM users WHERE username='noconsent'"),
      "registration needs agreement to the privacy notice")
tuid = sql("SELECT user_id FROM users WHERE username='twostep'")[0]["user_id"]
cons = sql("SELECT purpose, action, notice_version FROM consent_records WHERE user_id=%s ORDER BY consent_id", (tuid,))
check([(c["purpose"], c["action"]) for c in cons][:2] == [("ACCOUNT", "GIVEN"), ("MEDILOCKER", "GIVEN")] and cons[0]["notice_version"] == PRIV.NOTICE_VERSION,
      "registration records consent with the notice version")
# a changed notice is shown once
with app.app_context():
    dbm.execute("UPDATE users SET notice_version = 0 WHERE user_id = %s", (tuid,))
    dbm.commit()
r = cq6.get("/dashboard")
check(r.status_code == 302 and "/privacy/update" in r.headers["Location"], "an outdated agreement sends the person to the new notice first")
check(cq6.get("/profile").status_code == 200 and cq6.get("/export/everything.json").status_code == 200,
      "profile and downloads still work without agreeing")
check("Tick the box" in ppost(cq6, "/privacy/update", {}).get_data(as_text=True), "agreeing needs the tick")
ppost(cq6, "/privacy/update", {"consent": "yes"})
check(cq6.get("/dashboard").status_code == 200 and sql("SELECT notice_version FROM users WHERE user_id=%s", (tuid,))[0]["notice_version"] == PRIV.NOTICE_VERSION,
      "after agreeing, the app opens again")
# reminders on and off are recorded as consent
ppost(cq6, "/profile", {"action": "email", "email": "tara@example.com", "reminders": "1"})
ppost(cq6, "/profile", {"action": "email", "email": "tara@example.com"})
rem = [c["action"] for c in sql("SELECT action FROM consent_records WHERE user_id=%s AND purpose='REMINDERS' ORDER BY consent_id", (tuid,))]
check(rem == ["GIVEN", "WITHDRAWN"], "switching reminders on and off is recorded as consent given and withdrawn")

# ---- DPDP: withdrawing MediLocker consent
nurse2 = staff("demo_nurse")   # the first nurse client was logged out by the idle test
t_locker = sql("SELECT locker_id FROM users WHERE user_id=%s", (tuid,))[0]["locker_id"]
r = spost(nurse2, "/hospital/request", {"locker": t_locker, "purpose": "consultation", "sections": ["labs"], "hours": "24"}, follow=False)
treq1 = int(r.headers["Location"].rsplit("/", 1)[1])
ppost(cq6, "/locker", {"action": "approve", "id": str(treq1)})
check(doc.get(f"/hospital/patient/{treq1}").status_code == 200, "a hospital has open access to Tara's record")
r = spost(nurse2, "/hospital/request", {"locker": t_locker, "purpose": "followup", "hours": "2"}, follow=False)
treq2 = int(r.headers["Location"].rsplit("/", 1)[1])
check("not correct" in ppost(cq6, "/rights", {"action": "locker_off", "current_password": "nope"}).get_data(as_text=True),
      "switching MediLocker off needs the password")
ppost(cq6, "/rights", {"action": "locker_off", "current_password": "Step1234x"})
st = {r["request_id"]: r["status"] for r in sql("SELECT request_id, status FROM access_requests WHERE patient_id=%s", (tuid,))}
check(st[treq1] == "REVOKED" and st[treq2] == "DENIED", "withdrawing MediLocker consent ends open access and cancels waiting requests")
check(doc.get(f"/hospital/patient/{treq1}").status_code == 302, "the hospital loses access at once")
check("No MediLocker has this number" in spost(desk, "/hospital/find", {"locker": t_locker}).get_data(as_text=True),
      "a switched-off locker can't be found")
check("No MediLocker has this number" in spost(doc, "/hospital/emergency", dict(eg, locker=t_locker, second_code=fresh_code("demo_nurse"))).get_data(as_text=True),
      "and emergency access is not possible")
check("switched off" in cq6.get("/locker").get_data(as_text=True), "the locker page says MediLocker is off")
check("Tick the box" in ppost(cq6, "/rights", {"action": "locker_on"}).get_data(as_text=True), "switching it on again needs agreement")
ppost(cq6, "/rights", {"action": "locker_on", "consent": "yes"})
ml = [c["action"] for c in sql("SELECT action FROM consent_records WHERE user_id=%s AND purpose='MEDILOCKER' ORDER BY consent_id", (tuid,))]
check(ml == ["GIVEN", "WITHDRAWN", "GIVEN"], "every MediLocker consent change is recorded")
check("R***" not in spost(desk, "/hospital/find", {"locker": t_locker}).get_data(as_text=True)
      and "T***" in spost(desk, "/hospital/find", {"locker": t_locker}).get_data(as_text=True), "found again once switched on")

# ---- DPDP: nominee
ppost(cq6, "/locker", {"action": "invite", "locker": a_locker, "relationship": "Friend"})
tlink = sql("SELECT link_id FROM guardian_links WHERE patient_id=%s", (tuid,))[0]["link_id"]
check("Choose one of your guardians" in ppost(cq6, "/rights", {"action": "nominee", "link_id": str(tlink)}).get_data(as_text=True),
      "a nominee must be an active guardian (not just invited)")
c5.post("/locker", data={"csrf_token": token(c5, "/locker"), "action": "accept_link", "id": str(tlink)})
ppost(cq6, "/rights", {"action": "nominee", "link_id": str(tlink)})
check(sql("SELECT nominee_link_id FROM users WHERE user_id=%s", (tuid,))[0]["nominee_link_id"] == tlink, "nominee saved")
check("Choose one of your guardians" in ppost(cq6, "/rights", {"action": "nominee", "link_id": "999999"}).get_data(as_text=True),
      "someone else's link can't be the nominee")

# ---- DPDP: grievances
gr_out = len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))
check("at least 20" in ppost(cq6, "/rights", {"action": "grievance", "category": "ACCESS", "text": "short"}).get_data(as_text=True),
      "a grievance needs a description")
html = ppost(cq6, "/rights", {"action": "grievance", "category": "MEDILOCKER", "text": "I did not expect the desk to request my labs."}).get_data(as_text=True)
gref = re.search(r"Grievance (G-[A-Z0-9]{8}) received", html).group(1)
check(gref in html and "answer due by" in html, "grievance gets a reference number and a reply-by date")
check(fieldcrypt.is_encrypted(raw("SELECT text FROM grievances WHERE ref=%s", (gref,))[0]["text"]), "grievance text is stored encrypted")
check(len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml"))) == gr_out + 1, "the grievance officer is emailed")
import grievances  # noqa: E402
check(grievances.main(["list"]) == 0 and grievances.main(["reply", gref, "We checked: the desk asked because you came for a consultation."]) == 0,
      "grievances.py lists and answers")
html = cq6.get("/rights").get_data(as_text=True)
check("Answered" in html and "We checked: the desk asked" in html, "the answer appears on the person's rights page")

# ---- DPDP: the full download
import json as _json  # noqa: E402
r = cq6.get("/export/everything.json")
dump = _json.loads(r.get_data(as_text=True))
check(r.headers["Content-Disposition"].startswith("attachment") and dump["account"]["username"] == "twostep"
      and dump["medilocker"]["requests"] and dump["consent_records"] and dump["grievances"], "download everything includes MediLocker, consents and grievances")
check("enc1:" not in r.get_data(as_text=True) and "Step1234x" not in r.get_data(as_text=True) and "password_hash" not in r.get_data(as_text=True),
      "the download is decrypted and holds no password hash")

# ---- DPDP: delete keeps the access log a year without identity, then purge
logs_before = len(sql("SELECT 1 FROM access_log WHERE patient_id=%s", (tuid,)))
ppost(cq6, "/profile", {"action": "delete", "current_password": "Step1234x", "confirm_text": "DELETE"})
arch = raw("SELECT * FROM access_log_archive")
check(logs_before > 0 and len(arch) == logs_before, "after account delete the access log is kept in the archive")
check(all(len(a["subject_hash"]) == 64 and "user_id" not in a and "patient_id" not in a for a in arch), "without the person's identity")
check(not sql("SELECT 1 FROM consent_records WHERE user_id=%s", (tuid,)) and sql("SELECT user_id FROM grievances WHERE ref=%s", (gref,))[0]["user_id"] is None,
      "consent records go, the grievance stays without the account")
check(sql("SELECT nominee_link_id FROM users WHERE user_id=%s", (tuid,)) == [], "account and nominee link gone")
import purge_old_logs  # noqa: E402
with app.app_context():
    dbm.execute("UPDATE access_log_archive SET at = %s WHERE archive_id = %s", (datetime_mod.datetime.now() - datetime_mod.timedelta(days=400), arch[0]["archive_id"]))
    dbm.execute("INSERT INTO rate_events (bucket, ip_hash, at) VALUES ('login', 'x', %s)", (datetime_mod.datetime.now() - datetime_mod.timedelta(days=5),))
    dbm.commit()
purge_old_logs.main([])
check(len(raw("SELECT 1 FROM access_log_archive")) == logs_before - 1, "purge deletes archived log rows older than a year, keeps newer ones")
check(not raw("SELECT 1 FROM rate_events WHERE ip_hash = 'x'"), "purge deletes old sign-in limit records")

# ---- limits per address
spray = app.test_client()
spray.environ_base["REMOTE_ADDR"] = "10.9.9.9"
for i in range(20):
    spray.post("/login", data={"csrf_token": token(spray, "/login"), "username": f"nobody{i}", "password": "x"})
check("Too many attempts from your network" in spray.post("/login", data={"csrf_token": token(spray, "/login"), "username": "demo_asha",
                                                                          "password": "Reset1234"}).get_data(as_text=True),
      "20 failed logins from one address pause logins from it (even with the right password)")
other = app.test_client()
check(login(other, pw="Reset1234").status_code == 302, "other addresses are not affected")
check(not raw("SELECT 1 FROM rate_events WHERE ip_hash LIKE %s", ("%10.9.9.9%",)), "the address itself is not stored")
regs = app.test_client()
regs.environ_base["REMOTE_ADDR"] = "10.9.9.8"
for i in range(6):
    html = regs.post("/register", data={"csrf_token": token(regs, "/register"), "username": f"bulk{i}", "name": "Bulk", "password": "abcd1234x",
                                        "confirm_password": "abcd1234x", "date_of_birth": "1990-01-01", "gender": "MALE",
                                        "activity_level": "Light", "height_cm": "", "weight_kg": "", "consent": "yes"},
                     follow_redirects=True).get_data(as_text=True)
check("Too many attempts" in html and len(sql("SELECT 1 FROM users WHERE username LIKE 'bulk%%'")) == 5, "at most 5 new accounts an hour from one address")
sspray = app.test_client()
sspray.environ_base["REMOTE_ADDR"] = "10.9.9.7"
for i in range(20):
    sspray.post("/hospital/login", data={"csrf_token": token(sspray, "/hospital/login"), "hospital_code": "DEMOCITY", "username": f"x{i}", "password": "x"})
check("Too many attempts" in sspray.post("/hospital/login", data={"csrf_token": token(sspray, "/hospital/login"), "hospital_code": "DEMOCITY",
                                                                   "username": "demo_doctor", "password": "Demo1234"}).get_data(as_text=True),
      "staff logins are limited per address too")

# ---- new-device sign-in email
dev_before = len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))
nd = app.test_client()
login(nd, "demo_ravi")
mails = sorted(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))
check(len(mails) == dev_before + 1 and "New sign-in" in open(mails[-1], encoding="utf-8").read(), "a sign-in from a new browser emails the person")
nd.post("/logout", data={"csrf_token": token(nd, "/dashboard")})
login(nd, "demo_ravi")
check(len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml"))) == dev_before + 1, "the same browser again: no email")
check(all(len(r["token_hash"]) == 64 for r in raw("SELECT token_hash FROM user_devices")), "only a hash of the browser marker is stored")

# ---- staff watch list on the admin's review page
import locker_logic as LL2  # noqa: E402
old_limits = LL2.WATCH_PATIENTS_PER_DAY, LL2.WATCH_EMERGENCIES_PER_WEEK
hadmin2 = staff("demo_admin")
check("Nothing unusual" in hadmin2.get("/hospital/reviews").get_data(as_text=True), "watch list is empty with normal use")
LL2.WATCH_PATIENTS_PER_DAY, LL2.WATCH_EMERGENCIES_PER_WEEK = 0, 0
html = hadmin2.get("/hospital/reviews").get_data(as_text=True)
check("different patients on" in html and "emergency accesses in the last 7 days" in html, "unusual use is listed for the admin")
LL2.WATCH_PATIENTS_PER_DAY, LL2.WATCH_EMERGENCIES_PER_WEEK = old_limits
check("Two-step" in hadmin2.get("/hospital/staff").get_data(as_text=True), "the admin sees who has two-step sign-in")

# ====================================================================== version 4.2: standards (LOINC, ICD-10, FHIR, ABDM)
import io as _io  # noqa: E402
sys.path.insert(0, sp)
from validate_fhir import problems_in  # noqa: E402

# ---- ICD-10 on conditions
check("not an ICD-10" in rec({"action": "add_condition", "name": "Sugar", "icd10_code": "diabetes"}), "a malformed ICD-10 code is refused")
check("Choose a code from the list" in rec({"action": "add_condition", "name": "Sugar", "icd10_code": "Z99.9"}), "a code outside the list is refused")
rec({"action": "add_condition", "name": "Asthma", "icd10_code": "J45.9"})
rec({"action": "add_condition", "name": "Gout"})
codes = {c["name"]: c["icd10_code"] for c in sql("SELECT name, icd10_code FROM conditions WHERE user_id=%s", (ruid,))}
check(codes.get("Asthma") == "J45.9" and codes.get("Gout") == "M10.9", "a chosen code is saved, and a listed name brings its code")
check('title="ICD-10 code">J45.9<' in c9.get("/record").get_data(as_text=True), "the code is shown on the record page")
# ---- ABHA address
check("@abdm" in rec({"action": "abha", "abha": "", "abha_address": "ravi@gmail.com"}, "/locker"), "an ABHA address must end in @abdm")
rec({"action": "abha", "abha": "91 1234 5678 9012", "abha_address": "Ravi.Demo@abdm"}, "/locker")
check(fieldcrypt.is_encrypted(raw("SELECT abha_address FROM users WHERE user_id=%s", (ruid,))[0]["abha_address"])
      and sql("SELECT abha_address FROM users WHERE user_id=%s", (ruid,))[0]["abha_address"] == "ravi.demo@abdm", "ABHA address saved, encrypted")
# ---- patient's FHIR download
r = c9.get("/export/fhir.json")
fb = __import__("json").loads(r.get_data(as_text=True))
body = r.get_data(as_text=True)
check(r.mimetype == "application/fhir+json" and r.headers["Content-Disposition"].startswith("attachment"), "FHIR download is a file")
check(problems_in(fb) == [], "the patient's FHIR file is valid FHIR")
kinds = {e["resource"]["resourceType"] for e in fb["entry"]}
check({"Patient", "Observation", "Condition", "AllergyIntolerance", "MedicationStatement", "Composition"} <= kinds, "it holds results, conditions, allergies, medicines and visits")
check('"code": "1558-6"' in body and '"code": "J45.9"' in body and "ravi.demo@abdm" in body, "with LOINC and ICD-10 codes and the ABHA address")
check("enc1:" not in body and "password" not in body, "decrypted, and no secrets")
# ---- hospital: visit with an ICD-10 code, scoped FHIR download, consent record
nurse3 = staff("demo_nurse")
r = spost(nurse3, "/hospital/request", {"locker": r_locker, "purpose": "consultation", "sections": ["labs"], "hours": "2"}, follow=False)
req42 = int(r.headers["Location"].rsplit("/", 1)[1])
c9.post("/locker", data={"csrf_token": token(c9, "/locker"), "action": "approve", "id": str(req42)})
doc42 = staff("demo_doctor")
html = doc42.get(f"/hospital/patient/{req42}?section=labs").get_data(as_text=True)
check('title="LOINC code">1558-6<' in html, "LOINC codes are shown in the hospital's lab view")
check("not an ICD-10" in spost(doc42, f"/hospital/patient/{req42}/visit", {"visit_date": today.isoformat(), "diagnosis": "Wheeze", "icd10_code": "asthma"},
                               page=f"/hospital/patient/{req42}").get_data(as_text=True), "a malformed visit code is refused")
spost(doc42, f"/hospital/patient/{req42}/visit", {"visit_date": today.isoformat(), "diagnosis": "Asthma review", "icd10_code": "j45.9",
                                                   "treatment": "Inhaler as needed"}, page=f"/hospital/patient/{req42}")
vrow = sql("SELECT * FROM visit_records WHERE patient_id=%s AND icd10_code='J45.9'", (ruid,))
check(len(vrow) == 1 and LL.seal_ok(vrow[0], app.secret_key), "the visit is saved with its code and sealed (the code is in the seal)")
with app.app_context():
    dbm.execute("UPDATE visit_records SET icd10_code='J44.9' WHERE visit_id=%s", (vrow[0]["visit_id"],))
    dbm.commit()
check(not LL.seal_ok(sql("SELECT * FROM visit_records WHERE visit_id=%s", (vrow[0]["visit_id"],))[0], app.secret_key), "changing the code breaks the seal")
with app.app_context():
    dbm.execute("UPDATE visit_records SET icd10_code='J45.9' WHERE visit_id=%s", (vrow[0]["visit_id"],))
    dbm.commit()
seeded = [v for v in sql("SELECT * FROM visit_records WHERE patient_id=%s AND icd10_code='I10'", (ruid,))]
check(seeded and all(LL.seal_ok(v, app.secret_key) for v in seeded), "the demo visit (coded I10) is sealed correctly")
before = len(sql("SELECT 1 FROM access_log WHERE request_id=%s AND section='export:fhir'", (req42,)))
r = doc42.get(f"/hospital/patient/{req42}/fhir.json")
sb = __import__("json").loads(r.get_data(as_text=True))
skinds = {e["resource"]["resourceType"] for e in sb["entry"]}
check(r.status_code == 200 and problems_in(sb) == [], "the hospital's FHIR file is valid")
check("Observation" in skinds and "Composition" not in skinds and "MedicationStatement" in skinds,
      "it holds only the approved sections (summary and labs, not hospital records)")
check(len(sql("SELECT 1 FROM access_log WHERE request_id=%s AND section='export:fhir'", (req42,))) == before + 1, "the download is in the access log")
check("downloaded the approved parts" in c9.get("/locker").get_data(as_text=True), "and the patient sees it")
check(desk.get(f"/hospital/patient/{req42}/fhir.json").status_code == 403, "desk staff can't download")
check(odoc.get(f"/hospital/patient/{req42}/fhir.json").status_code == 404, "another hospital can't download")
art = __import__("json").loads(c9.get(f"/locker/requests/{req42}/consent.json").get_data(as_text=True))
check(art["status"] == "GRANTED" and art["purpose"]["code"] == "CAREMGT" and art["patient"]["id"] == "ravi.demo@abdm"
      and "DiagnosticReport" in art["hiTypes"], "the patient sees the request as an ABDM consent record")
cp_other = patient_client("newuser2")
check(cp_other.get(f"/locker/requests/{req42}/consent.json").status_code == 404, "someone else can't see that consent record")
check(doc42.get(f"/hospital/requests/{req42}/consent.json").status_code == 200 and odoc.get(f"/hospital/requests/{req42}/consent.json").status_code == 404,
      "the hospital sees its own consent records only")
c9.post("/locker", data={"csrf_token": token(c9, "/locker"), "action": "revoke", "id": str(req42)})
check(doc42.get(f"/hospital/patient/{req42}/fhir.json").status_code == 302, "no download after the patient ends access")
# ---- admin: HFR and HPR IDs
hadm42 = staff("demo_admin")
check("IN followed by 10 digits" in spost(hadm42, "/hospital/staff", {"action": "hfr", "hfr_id": "123"}, page="/hospital/staff").get_data(as_text=True), "a bad HFR ID is refused")
spost(hadm42, "/hospital/staff", {"action": "hfr", "hfr_id": "in2910000123"}, page="/hospital/staff")
check(sql("SELECT hfr_id FROM hospitals WHERE hospital_code='DEMOCITY'")[0]["hfr_id"] == "IN2910000123", "the admin saves the hospital's HFR ID")
did = sql("SELECT staff_id FROM staff WHERE username='demo_doctor'")[0]["staff_id"]
spost(hadm42, "/hospital/staff", {"action": "hpr", "id": str(did), "hpr_id": "71123456789012"}, page="/hospital/staff")
check(sql("SELECT hpr_id FROM staff WHERE staff_id=%s", (did,))[0]["hpr_id"] == "71123456789012", "the admin saves a doctor's HPR ID")
check("HPR ID is 14 digits" in spost(hadm42, "/hospital/staff", {"action": "add", "username": "hpr_bad", "name": "X", "role": "DOCTOR", "hpr_id": "12"},
                                     page="/hospital/staff").get_data(as_text=True), "a bad HPR ID is refused")
art = __import__("json").loads(doc42.get(f"/hospital/requests/{req42}/consent.json").get_data(as_text=True))
check(art["hiu"]["id"] == "IN2910000123", "consent records name the hospital by its HFR ID")
# ---- FHIR import into the lab report form
ci = app.test_client()
login(ci, pw="Reset1234")
before = len(sql("SELECT 1 FROM health_records WHERE user_id=%s", (uid,)))
r = ci.post("/health/import", data={"csrf_token": token(ci, "/health/import"), "report": (_io.BytesIO(body.encode()), "ravi.json")},
            content_type="multipart/form-data")
html = r.get_data(as_text=True)
check(re.search(r"\d+ values? (were|was) read from ravi.json", html) is not None and "From a FHIR file" in html, "a FHIR file fills the lab report form")
check(len(sql("SELECT 1 FROM health_records WHERE user_id=%s", (uid,))) == before, "nothing is saved until the person checks and saves")
r = ci.post("/health/import", data={"csrf_token": token(ci, "/health/import"), "report": (_io.BytesIO(b"{not json"), "x.json")}, content_type="multipart/form-data")
check("not valid JSON" in r.get_data(as_text=True), "a broken FHIR file is refused politely")
r = ci.post("/health/import", data={"csrf_token": token(ci, "/health/import"), "report": (_io.BytesIO(b'{"resourceType": "Patient"}'), "p.json")},
            content_type="multipart/form-data")
check("No lab values" in r.get_data(as_text=True), "a FHIR file without lab values is explained")

# ====================================================================== version 5.0
cv = app.test_client()
login(cv, "demo_ravi")


def vpost(url, data, cl=None, follow=True):
    cl = cl or cv
    return cl.post(url, data=dict({"csrf_token": token(cl, url.split("#")[0])}, **data), follow_redirects=follow)


# a recent day with no blood pressure, glucose or haemoglobin result yet (the demo data's dates move with today,
# so a fixed "2 days ago" can land on a demo result and turn the save into a "replace it?" question)
d5 = next(d for d in (today - timedelta(days=k) for k in range(2, 60))
          if not sql("SELECT 1 FROM health_records WHERE user_id=%s AND test_date=%s AND test_id IN (3,4,5,7)",
                     (ruid, d))).isoformat()
# ---- blood pressure as one entry; another unit
html = vpost("/health", {"test_id": "3", "value": "132/84", "test_date": d5}).get_data(as_text=True)
bp = {r["test_id"]: r["val"] for r in sql("SELECT test_id, `value` AS val FROM health_records WHERE user_id=%s AND test_date=%s AND test_id IN (3,4)", (ruid, d5))}
check(float(bp.get(3, 0)) == 132 and float(bp.get(4, 0)) == 84, "120/80 typed once saves systolic and diastolic")
check("first number (systolic) is the bigger" in vpost("/health", {"test_id": "3", "value": "80/120", "test_date": d5}).get_data(as_text=True),
      "a reversed blood pressure is refused")
vpost("/health", {"test_id": "5", "value": "6.1", "unit_alt": "mmol/L", "test_date": d5, "confirmed": ""})
row = sql("SELECT `value` AS val, remarks FROM health_records WHERE user_id=%s AND test_date=%s AND test_id=5", (ruid, d5))
check(row and float(row[0]["val"]) == 110 and "converted from 6.1 mmol/L" in (row[0]["remarks"] or ""), "glucose typed in mmol/L is converted to mg/dL and noted")
check("convert mmol/L for Hemoglobin" in vpost("/health", {"test_id": "7", "value": "13", "unit_alt": "mmol/L", "test_date": d5}).get_data(as_text=True),
      "a unit the app can't convert for that test is refused")
d6 = next(d for d in (today - timedelta(days=k) for k in range(3, 60))
          if d.isoformat() != d5 and not sql("SELECT 1 FROM health_records WHERE user_id=%s AND test_date=%s", (ruid, d))).isoformat()
vpost("/health/lab-report", {"test_date": d6, "v-3": "128/82", "v-32": "5.2", "u-32": "mmol/L"})
lr = {r["test_id"]: float(r["val"]) for r in sql("SELECT test_id, `value` AS val FROM health_records WHERE user_id=%s AND test_date=%s", (ruid, d6))}
check(lr.get(3) == 128 and lr.get(4) == 82 and lr.get(32) == 201, "the lab report form takes 128/82 and cholesterol in mmol/L")

# ---- private records: hidden from hospitals unless the patient allows them
hbp = find(sql("SELECT condition_id, name FROM conditions WHERE user_id=%s", (ruid,)), name="High blood pressure")["condition_id"]
vpost("/record", {"action": "private_condition", "id": str(hbp)})
check(sql("SELECT is_sensitive FROM conditions WHERE condition_id=%s", (hbp,))[0]["is_sensitive"], "a condition can be marked private")
check("Private" in cv.get("/record").get_data(as_text=True), "and shows a Private label")
vpost("/record", {"action": "add_medicine", "name": "Sertraline", "kind": "MEDICINE", "private": "1", "dose_times": ["morning", "night"]})
sert = find(sql("SELECT medication_id, name, is_sensitive, dose_times FROM medications WHERE user_id=%s", (ruid,)), name="Sertraline")
check(sert["is_sensitive"] and sert["dose_times"] == "morning,night", "a medicine can be private, with its dose times")
nurse5 = staff("demo_nurse")
doc5 = staff("demo_doctor")


def new_request(sections, private=False):
    r = spost(nurse5, "/hospital/request", {"locker": r_locker, "purpose": "consultation", "sections": sections, "hours": "2"}, follow=False)
    rid = int(r.headers["Location"].rsplit("/", 1)[1])
    data = {"action": "approve", "id": str(rid)}
    if private:
        data["private"] = "1"
    vpost("/locker", data)
    return rid


rq_a = new_request(["history", "labs"])
html = doc5.get(f"/hospital/patient/{rq_a}").get_data(as_text=True) + doc5.get(f"/hospital/patient/{rq_a}?section=history").get_data(as_text=True)
check("High blood pressure" not in html and "Sertraline" not in html and "Amlodipine" in html, "private records are hidden from the hospital")
fb5 = doc5.get(f"/hospital/patient/{rq_a}/fhir.json").get_data(as_text=True)
check("High blood pressure" not in fb5 and "Sertraline" not in fb5, "and left out of the hospital's FHIR file")
check('class="spark"' in doc5.get(f"/hospital/patient/{rq_a}?section=labs").get_data(as_text=True), "the hospital's lab view has trend lines")
spost(doc5, f"/hospital/patient/{rq_a}/reuse", {"test_id": "32"}, page=f"/hospital/patient/{rq_a}?section=labs")
spost(doc5, f"/hospital/patient/{rq_a}/reuse", {"test_id": "32"}, page=f"/hospital/patient/{rq_a}?section=labs")
check(len(sql("SELECT 1 FROM result_reuse WHERE request_id=%s", (rq_a,))) == 1, "'used, no repeat test' is counted once per test")
check(spost(doc5, f"/hospital/patient/{rq_a}/reuse", {"test_id": "999"}, page=f"/hospital/patient/{rq_a}").status_code == 400, "only a real result can be marked used")
rq_b = new_request(["history"], private=True)
html = doc5.get(f"/hospital/patient/{rq_b}?section=history").get_data(as_text=True)
check("High blood pressure" in html and "Sertraline" in html and "chose to also show records they marked private" in html,
      "the patient can allow private records for one visit")
check("sensitive" in sql("SELECT scopes FROM access_requests WHERE request_id=%s", (rq_b,))[0]["scopes"]
      and ">Sensitive<" not in html, "that is stored with the request, without an extra tab")

# ---- family profiles and children's lockers
cf = patient_client("famparent", "Family1234x")
fuid = sql("SELECT user_id FROM users WHERE username='famparent'")[0]["user_id"]
check(cf.get("/family").status_code == 200, "the Family page opens")
kid_dob = date(today.year - 6, 3, 15).isoformat()
check("under 18" in vpost("/family/add", {"name": "Old Kid", "date_of_birth": date(today.year - 20, 1, 1).isoformat(), "gender": "MALE",
                                          "consent": "yes"}, cl=cf).get_data(as_text=True), "a child's profile is for under-18s")
check("Tick the box" in vpost("/family/add", {"name": "Meera", "date_of_birth": kid_dob, "gender": "FEMALE"}, cl=cf).get_data(as_text=True),
      "adding a child needs the parent's consent")
html = vpost("/family/add", {"name": "Meera", "date_of_birth": kid_dob, "gender": "FEMALE", "consent": "yes"}, cl=cf).get_data(as_text=True)
kid = sql("SELECT user_id, username, locker_id, managed_by FROM users WHERE managed_by=%s", (fuid,))[0]
check(kid["locker_id"] and kid["managed_by"] == fuid and "looking after <b>Meera</b>" in html, "the child gets a profile, a MediLocker number, and the parent switches to it")
cons = sql("SELECT purpose, given_by_user_id FROM consent_records WHERE user_id=%s", (kid["user_id"],))
check(len(cons) == 2 and all(c["given_by_user_id"] == fuid for c in cons), "the parent's consent is recorded for the child")
check(sql("SELECT relationship, status FROM guardian_links WHERE patient_id=%s AND guardian_user_id=%s", (kid["user_id"], fuid))[0]["status"] == "ACTIVE",
      "the parent is the child's guardian")
vpost("/health", {"test_id": "7", "value": "11.5", "test_date": (today - timedelta(days=1)).isoformat()}, cl=cf)
check(sql("SELECT 1 FROM health_records WHERE user_id=%s AND test_id=7", (kid["user_id"],)) and
      not sql("SELECT 1 FROM health_records WHERE user_id=%s AND test_id=7", (fuid,)), "a result added while looking after the child goes to the child")
check("No range" in cf.get("/health").get_data(as_text=True) or "NO RANGE" in cf.get("/health").get_data(as_text=True), "adult ranges are not used for a child")
check("Check-ups for children" in cf.get("/checkups").get_data(as_text=True), "the check-ups page says adult plans don't apply")
check("Family1234x" not in cf.get("/profile").get_data(as_text=True) and "famparent" in cf.get("/profile").get_data(as_text=True),
      "Profile stays the parent's own account while looking after the child")
c_login = app.test_client()
check("Invalid" in c_login.post("/login", data={"csrf_token": token(c_login, "/login"), "username": kid["username"], "password": "x"}).get_data(as_text=True),
      "a child's profile can't sign in")
# a hospital request for the child comes to the parent
nurseF = staff("demo_nurse")
r = spost(nurseF, "/hospital/request", {"locker": kid["locker_id"], "purpose": "consultation", "sections": ["labs"], "hours": "2"}, follow=False)
kreq = int(r.headers["Location"].rsplit("/", 1)[1])
vpost("/family/switch", {"id": "me"}, cl=cf)
check("Meera" in cf.get("/locker").get_data(as_text=True), "the parent sees the child's request on their own MediLocker page")
vpost("/locker", {"action": "approve", "id": str(kreq)}, cl=cf)
check(sql("SELECT status, decided_by_user_id FROM access_requests WHERE request_id=%s", (kreq,))[0]["decided_by_user_id"] == fuid,
      "the parent approves it, recorded as the parent")
# someone else's child: not reachable
check(vpost("/family/switch", {"id": str(kid["user_id"])}).status_code == 404, "another account can't switch to someone's child")
with cv.session_transaction() as sess:
    sess["acting_for"] = kid["user_id"]
check("Meera" not in cv.get("/dashboard", follow_redirects=True).get_data(as_text=True), "a forged 'looking after' in the session is refused")
check("You look after a child" in vpost("/profile", {"action": "delete", "current_password": "Family1234x", "confirm_text": "DELETE"}, cl=cf).get_data(as_text=True),
      "a parent can't delete their account while looking after a child")
# handover at 18
with app.app_context():
    dbm.execute("UPDATE users SET date_of_birth=%s WHERE user_id=%s", (date(today.year - 18, 1, 1), kid["user_id"]))
    dbm.commit()
check(vpost("/family/switch", {"id": str(kid["user_id"])}, cl=cf, follow=False).headers["Location"].endswith("/family"), "at 18 the parent can't switch to the profile any more")
html = vpost("/family/handover", {"id": str(kid["user_id"])}, cl=cf).get_data(as_text=True)
hcode = re.search(r'id="handover-code">([A-Z0-9-]+)<', html).group(1)
cy = app.test_client()
check("not right" in cy.post("/claim", data={"csrf_token": token(cy, "/claim"), "code": "AAAA-BBBB-CCCC", "username": "meera18", "password": "Meera1234x",
                                             "confirm_password": "Meera1234x", "consent": "yes"}).get_data(as_text=True), "a wrong handover code is refused")
cy.post("/claim", data={"csrf_token": token(cy, "/claim"), "code": hcode.lower(), "username": "meera18", "password": "Meera1234x",
                        "confirm_password": "Meera1234x", "consent": "yes"}, follow_redirects=True)
row = sql("SELECT username, managed_by, handover_hash FROM users WHERE user_id=%s", (kid["user_id"],))[0]
check(row["username"] == "meera18" and row["managed_by"] is None and row["handover_hash"] is None, "at 18 the young person claims the profile")
check(not sql("SELECT 1 FROM guardian_links WHERE patient_id=%s AND guardian_user_id=%s", (kid["user_id"], fuid)), "and the parent's link ends")
check(login(app.test_client(), "meera18", "Meera1234x").status_code == 302, "they log in with their own password")
cy2 = app.test_client()
check("not right" in cy2.post("/claim", data={"csrf_token": token(cy2, "/claim"), "code": hcode, "username": "meera19", "password": "Meera1234x",
                                              "confirm_password": "Meera1234x", "consent": "yes"}).get_data(as_text=True), "a handover code works once")
# deleting a child's profile
vpost("/family/add", {"name": "Arun", "date_of_birth": kid_dob, "gender": "MALE", "consent": "yes"}, cl=cf)
arun = sql("SELECT user_id FROM users WHERE managed_by=%s", (fuid,))[0]["user_id"]
vpost("/family/delete", {"id": str(arun), "current_password": "wrong"}, cl=cf)
check(sql("SELECT 1 FROM users WHERE user_id=%s", (arun,)), "deleting a child's profile needs the parent's password")
vpost("/family/delete", {"id": str(arun), "current_password": "Family1234x"}, cl=cf)
check(not sql("SELECT 1 FROM users WHERE user_id=%s", (arun,)), "the parent can delete a child's profile")

# ---- document vault
pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
r = cv.post("/documents", data={"csrf_token": token(cv, "/documents"), "action": "upload", "title": "Discharge summary, City Care",
                                "category": "discharge", "doc_date": (today - timedelta(days=30)).isoformat(),
                                "file": (_io.BytesIO(pdf), "discharge.pdf")}, content_type="multipart/form-data", follow_redirects=True)
doc = sql("SELECT document_id, title, mime FROM documents WHERE user_id=%s", (ruid,))
check(doc and doc[0]["mime"] == "application/pdf" and doc[0]["title"] == "Discharge summary, City Care", "a PDF is stored in the document vault")
stored = raw("SELECT content, title FROM documents WHERE document_id=%s", (doc[0]["document_id"],))[0]
check(b"%PDF" not in bytes(stored["content"]) and fieldcrypt.is_encrypted(stored["title"]), "the file and its name are stored encrypted")
r = cv.get(f"/documents/{doc[0]['document_id']}")
check(r.data == pdf and r.headers["Content-Disposition"].startswith("attachment") and "sandbox" in r.headers["Content-Security-Policy"],
      "it downloads unchanged, as an attachment")
r = cv.post("/documents", data={"csrf_token": token(cv, "/documents"), "action": "upload", "title": "Fake", "category": "other",
                                "file": (_io.BytesIO(b"<html><script>alert(1)</script>"), "x.pdf")}, content_type="multipart/form-data")
check("Only PDF, JPG and PNG" in r.get_data(as_text=True), "a file that is not really a PDF or picture is refused, whatever its name")
check(c9.get(f"/documents/{doc[0]['document_id']}").status_code in (200, 404), "(setup)")
check(cf.get(f"/documents/{doc[0]['document_id']}").status_code == 404, "someone else can't download it")
rq_d = new_request(["documents"])
html = doc5.get(f"/hospital/patient/{rq_d}?section=documents").get_data(as_text=True)
check("Discharge summary, City Care" in html, "a hospital sees documents when the request includes them")
r = doc5.get(f"/hospital/patient/{rq_d}/doc/{doc[0]['document_id']}")
check(r.data == pdf and sql("SELECT 1 FROM access_log WHERE request_id=%s AND section='document'", (rq_d,)), "the hospital download is logged")
check(doc5.get(f"/hospital/patient/{rq_a}/doc/{doc[0]['document_id']}").status_code == 403, "not through a request without documents")
fbd = __import__("json").loads(cv.get("/export/fhir.json").get_data(as_text=True))
check(any(e["resource"]["resourceType"] == "DocumentReference" for e in fbd["entry"]) and problems_in(fbd) == [], "documents appear in the FHIR file, still valid")
vpost("/documents", {"action": "private", "id": str(doc[0]["document_id"])})
check("Discharge summary" not in doc5.get(f"/hospital/patient/{rq_d}?section=documents").get_data(as_text=True)
      and doc5.get(f"/hospital/patient/{rq_d}/doc/{doc[0]['document_id']}").status_code == 404, "a private document is hidden from the hospital")
vpost("/documents", {"action": "private", "id": str(doc[0]["document_id"])})

# ---- share with a doctor or carer
check("Write who the link is for" in vpost("/share", {"action": "create", "days": "7"}).get_data(as_text=True), "a share link needs a name")
html = vpost("/share", {"action": "create", "label": "Dr Mehta", "days": "7", "sections": ["labs", "documents"]}).get_data(as_text=True)
surl = re.search(r'id="share-url">([^<]+)<', html).group(1)
spath = surl.split("localhost", 1)[-1]
check(not sql("SELECT 1 FROM share_links WHERE token_hash=%s", (spath.rsplit("/", 1)[1],)), "only a hash of the link is stored")
anon = app.test_client()
html = anon.get(spath).get_data(as_text=True)
check("Ravi" in html and "Penicillin" in html and "Discharge summary" in html and "Total Cholesterol" in html, "the link shows the chosen sections, without logging in")
check("High blood pressure" not in html and "Sertraline" not in html, "private records are never shared by link")
check(anon.get(f"{spath}/doc/{doc[0]['document_id']}").data == pdf, "shared documents download")
check("opened 2 times" in cv.get("/share").get_data(as_text=True), "each opening is shown to the patient")
lid = sql("SELECT link_id FROM share_links WHERE user_id=%s ORDER BY link_id DESC", (ruid,))[0]["link_id"]
vpost("/share", {"action": "end", "id": str(lid)})
check(anon.get(spath).status_code == 404, "an ended link stops working")
check(anon.get("/s/notarealtoken").status_code == 404, "a made-up link shows nothing")
html = vpost("/share", {"action": "create", "label": "Brother", "days": "1", "pin": "4321"}).get_data(as_text=True)
ppath = re.search(r'id="share-url">([^<]+)<', html).group(1).split("localhost", 1)[-1]
an2 = app.test_client()
check("Enter the PIN" in an2.get(ppath).get_data(as_text=True), "a link with a PIN asks for it")
check("not right" in an2.post(ppath, data={"csrf_token": token(an2, ppath), "pin": "0000"}).get_data(as_text=True), "a wrong PIN is refused")
an2.post(ppath, data={"csrf_token": token(an2, ppath), "pin": "4321"})
check("Ravi" in an2.get(ppath).get_data(as_text=True), "the right PIN opens it")
an3 = app.test_client()
an3.environ_base["REMOTE_ADDR"] = "10.55.0.1"
for i in range(4):          # one wrong PIN was already typed above: 5 in all
    an3.post(ppath, data={"csrf_token": token(an3, ppath), "pin": f"11{i}1"})
check(an3.get(ppath).status_code == 404, "5 wrong PINs end the link")

# ---- phone health app import
apple = ("""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE HealthData [
<!ELEMENT HealthData (ExportDate,Me,(Record|Workout)*)>
]>
<HealthData locale="en_IN"><ExportDate value="2026-12-07 08:00:00 +0530"/><Me HKCharacteristicTypeIdentifierBiologicalSex="HKBiologicalSexMale"/>
""" + "".join(f'<Record type="HKQuantityTypeIdentifierStepCount" unit="count" value="{n}" startDate="{(today - timedelta(days=d)).isoformat()} 09:00:00 +0530" endDate="{(today - timedelta(days=d)).isoformat()} 09:30:00 +0530"/>'
              for d in (1, 2, 3) for n in (3000, 2500)) + f'''
<Record type="HKQuantityTypeIdentifierBodyMass" unit="lb" value="176" startDate="{(today - timedelta(days=1)).isoformat()} 07:00:00 +0530" endDate="{(today - timedelta(days=1)).isoformat()} 07:00:00 +0530"/>
<Record type="HKQuantityTypeIdentifierBloodPressureSystolic" unit="mmHg" value="131" startDate="{(today - timedelta(days=9)).isoformat()} 08:00:00 +0530" endDate="{(today - timedelta(days=9)).isoformat()} 08:00:00 +0530"/>
<Record type="HKQuantityTypeIdentifierBloodPressureDiastolic" unit="mmHg" value="83" startDate="{(today - timedelta(days=9)).isoformat()} 08:00:00 +0530" endDate="{(today - timedelta(days=9)).isoformat()} 08:00:00 +0530"/>
<Record type="HKCategoryTypeIdentifierSleepAnalysis" value="HKCategoryValueSleepAnalysisAsleepCore" startDate="{(today - timedelta(days=2)).isoformat()} 23:00:00 +0530" endDate="{(today - timedelta(days=1)).isoformat()} 06:30:00 +0530"/>
</HealthData>''').encode()
import zipfile as _zip  # noqa: E402
zb = _io.BytesIO()
with _zip.ZipFile(zb, "w") as z:
    z.writestr("apple_health_export/export.xml", apple)
r = cv.post("/lifestyle/import", data={"csrf_token": token(cv, "/lifestyle/import"), "file": (_io.BytesIO(zb.getvalue()), "export.zip")},
            content_type="multipart/form-data")
html = r.get_data(as_text=True)
payload = re.search(r'name="payload" value="([^"]+)"', html)
check(payload and "Import these" in html, "an Apple Health export is read into a preview")
import html as _html  # noqa: E402
pl = __import__("json").loads(_html.unescape(payload.group(1)))
d1 = (today - timedelta(days=1)).isoformat()
check(pl[d1]["steps"] == "5500" and pl[d1]["weight_kg"] == "79.8" and pl[d1]["sleep_hours"] == "7.5", "steps are added up, pounds become kg, sleep is counted per night")
with app.app_context():
    for back in (1, 2, 3):       # the demo has lifestyle entries most days: start these three empty
        dbm.execute("DELETE FROM lifestyle_records WHERE user_id=%s AND record_date=%s", (ruid, today - timedelta(days=back)))
    dbm.execute("INSERT INTO lifestyle_records (user_id, record_date, steps) VALUES (%s, %s, 9999)", (ruid, today - timedelta(days=2)))
    dbm.commit()
vpost("/lifestyle/import", {"action": "confirm", "payload": _html.unescape(payload.group(1))})
check(sql("SELECT steps FROM lifestyle_records WHERE user_id=%s AND record_date=%s", (ruid, today - timedelta(days=2)))[0]["steps"] == 9999,
      "a value the person typed is never overwritten")
check(sql("SELECT steps FROM lifestyle_records WHERE user_id=%s AND record_date=%s", (ruid, today - timedelta(days=3)))[0]["steps"] == 5500,
      "empty days are filled in")
bp9 = {r["test_id"]: float(r["val"]) for r in sql("SELECT test_id, `value` AS val FROM health_records WHERE user_id=%s AND test_date=%s AND test_id IN (3,4)",
                                                   (ruid, today - timedelta(days=9)))}
check(bp9 == {3: 131.0, 4: 83.0}, "blood pressure from the phone is saved as results")
evil = b'<?xml version="1.0"?><!DOCTYPE HealthData [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;">]><HealthData>&b;</HealthData>'
r = cv.post("/lifestyle/import", data={"csrf_token": token(cv, "/lifestyle/import"), "file": (_io.BytesIO(evil), "export.xml")}, content_type="multipart/form-data")
check("declares XML entities" in r.get_data(as_text=True), "an XML file with entities (a known attack) is refused")
csvf = f"date,steps,weight_kg\n{(today - timedelta(days=20)).isoformat()},8000,80.5\nnot-a-date,1,1\n".encode()
r = cv.post("/lifestyle/import", data={"csrf_token": token(cv, "/lifestyle/import"), "file": (_io.BytesIO(csvf), "steps.csv")}, content_type="multipart/form-data")
check("1 day" in r.get_data(as_text=True), "a CSV file is read too (bad rows skipped)")
# tampered confirm payload: impossible values are dropped
vpost("/lifestyle/import", {"action": "confirm", "payload": '{"%s": {"steps": "9999999", "weight_kg": "5"}}' % (today - timedelta(days=40)).isoformat()})
check(not sql("SELECT 1 FROM lifestyle_records WHERE user_id=%s AND (steps = 9999999 OR weight_kg = 5)", (ruid,)), "impossible values in a changed preview are ignored")

# ---- medicine chart and today's doses
html = cv.get("/dashboard").get_data(as_text=True)
check("Today's medicines" in _html.unescape(html) and "Sertraline" in html, "today's doses show on the dashboard")
vpost("/medicines/dose", {"id": str(sert["medication_id"]), "slot": "morning"})
check(sql("SELECT 1 FROM dose_log WHERE medication_id=%s AND slot='morning'", (sert["medication_id"],)), "a dose can be ticked as taken")
check("1 of " in cv.get("/dashboard").get_data(as_text=True), "and counts towards the last 7 days")
vpost("/medicines/dose", {"id": str(sert["medication_id"]), "slot": "morning"})
check(not sql("SELECT 1 FROM dose_log WHERE medication_id=%s AND slot='morning'", (sert["medication_id"],)), "ticking again undoes it")
check(vpost("/medicines/dose", {"id": str(sert["medication_id"]), "slot": "afternoon"}).status_code == 400, "only the medicine's own times can be ticked")
check(cf.post("/medicines/dose", data={"csrf_token": token(cf, "/dashboard"), "id": str(sert["medication_id"]), "slot": "night"}).status_code == 400,
      "nobody else can tick someone's dose")
html = cv.get("/medicines/chart").get_data(as_text=True)
check("Sertraline" in html and "Night" in html, "the printable medicine chart lists medicines and times")

# ---- Hindi, the leaflet, pilot measures, anonymised statistics
ch = app.test_client()
ch.post("/lang", data={"csrf_token": token(ch, "/login"), "lang": "hi", "next": "/login"})
html = ch.get("/login").get_data(as_text=True)
check("फिर से स्वागत है" in html and 'lang="hi"' in html, "the log-in page can be shown in Hindi")
check("गोपनीयता सूचना" in ch.get("/privacy").get_data(as_text=True) and "डेटा संरक्षण बोर्ड" in ch.get("/privacy").get_data(as_text=True),
      "the privacy notice has a full Hindi version")
check("मेडीलॉकर: आपका स्वास्थ्य रिकॉर्ड" in ch.get("/leaflet").get_data(as_text=True), "the patient leaflet in Hindi")
ch.post("/lang", data={"csrf_token": token(ch, "/login"), "lang": "en", "next": "/login"})
check("Welcome back" in ch.get("/login").get_data(as_text=True), "and back to English")
r = ch.post("/lang", data={"csrf_token": token(ch, "/login"), "lang": "fr", "next": "//evil.example"})
check("evil" not in r.headers.get("Location", "") and "lang=fr" not in r.headers.get("Set-Cookie", ""), "an unknown language or an outside address is ignored")
check("Nothing opens without you" in app.test_client().get("/leaflet").get_data(as_text=True), "the English leaflet is public")
hadmP = staff("demo_admin")
html = hadmP.get("/hospital/pilot").get_data(as_text=True)
check("Repeat tests avoided" in html and "Requests to patients" in html, "the hospital admin sees pilot measures")
check(re.search(r"Repeat tests avoided</span><span class=\"stat-value\">(\d+)", html).group(1) != "0", "repeat tests avoided are counted")
check(doc5.get("/hospital/pilot").status_code == 403, "only admins see pilot measures")
sys.path.insert(0, project)
import public_stats  # noqa: E402
rep = public_stats.gather()
text = public_stats.as_text(rep)
check("People by age band and sex" in text and "<5" in text and "Ravi" not in text and "demo_" not in text, "public_stats makes an anonymised report")

print("\n%d failures" % len(fails))
for f in fails:
    print(" -", f)
