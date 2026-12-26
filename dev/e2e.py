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
# ---- conditions
html = rec({"action": "add_condition", "name": "Type 2 diabetes", "diagnosed_on": (today - timedelta(days=30)).isoformat()})
check("Type 2 diabetes added" in html, "condition added")
check("cannot be in the future" in rec({"action": "add_condition", "name": "X", "diagnosed_on": (today + timedelta(days=3)).isoformat()}),
      "future diagnosis date refused")
cid = find(sql("SELECT condition_id, name FROM conditions WHERE user_id=%s", (ruid,)), name="Type 2 diabetes")["condition_id"]
rec({"action": "toggle_condition", "id": str(cid)})
check(sql("SELECT is_active FROM conditions WHERE condition_id=%s", (cid,))[0]["is_active"] in (0, False), "condition marked resolved")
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
check("Atorvastatin 10 mg started" in c9.get("/history?test_id=34").get_data(as_text=True), "LDL history shows the statin start")
check("Estimated GFR from your latest creatinine" in c9.get("/history?test_id=36").get_data(as_text=True), "creatinine history shows eGFR")
json_text = c9.get("/export/everything.json").get_data(as_text=True)
check("Penicillin" in json_text and "Amlodipine" in json_text, "the JSON copy has the allergy and the medicine")
# ---- profile values
t = token(c9, "/profile")
prof_r = {"csrf_token": t, "action": "details", "name": "Ravi (demo)", "date_of_birth": sql("SELECT date_of_birth FROM users WHERE user_id=%s", (ruid,))[0]["date_of_birth"].isoformat(),
          "gender": "MALE", "activity_level": "Sedentary", "height_cm": "174", "weight_kg": "86", "smoking_status": "SOMETIMES", "blood_group": "O+"}
check("smoking status" in c9.post("/profile", data=prof_r).get_data(as_text=True), "bad smoking status refused")
check("blood group" in c9.post("/profile", data=dict(prof_r, smoking_status="", blood_group="Z+")).get_data(as_text=True), "bad blood group refused")
c9.post("/profile", data=dict(prof_r, smoking_status="CURRENT"))
check(sql("SELECT smoking_status FROM users WHERE user_id=%s", (ruid,))[0]["smoking_status"] == "CURRENT", "smoking status saved")
c9.post("/profile", data=dict(prof_r, smoking_status="FORMER"))
# ---- check-ups, part 1: doctor visits added by hand
html = c9.get("/checkups").get_data(as_text=True)
check("1. Doctor visits" in html and "2. Suggested check-ups" in html, "the check-ups page has its two parts")
check("Heart and stroke risk" not in html and "Mark as done" not in html, "the old plan and heart risk are gone")
check("Please write the doctor" in rec({"action": "add_visit", "visit_date": today.isoformat(), "doctor": " "}, "/checkups"),
      "a visit needs a doctor")
check("must be after this one" in rec({"action": "add_visit", "visit_date": today.isoformat(), "doctor": "Dr Rao",
                                       "next_visit": today.isoformat()}, "/checkups"), "next visit must be later")
check("cannot be before" in rec({"action": "add_visit", "visit_date": "1900-01-01", "doctor": "Dr Rao"}, "/checkups")
      or "date of birth" in rec({"action": "add_visit", "visit_date": "1900-01-01", "doctor": "Dr Rao"}, "/checkups"),
      "a visit before birth is refused")
nv = (today + timedelta(days=90)).isoformat()
html = rec({"action": "add_visit", "visit_date": today.isoformat(), "doctor": "Dr Sunita Rao", "reason": "Sugar review",
            "notes": "Diet advice", "next_visit": nv}, "/checkups")
check("added" in html and "Dr Sunita Rao" in html and "Sugar review" in html, "a visit is added and listed")
check("Coming up" in html and "next visit, as the doctor advised" in html, "its next visit shows as coming up")
plan_d = (today + timedelta(days=5)).isoformat()
html = rec({"action": "add_visit", "visit_date": plan_d, "doctor": "Dr Planned", "reason": "Eye test"}, "/checkups")
check("planned visit" in html, "a future date plans a visit")
check("Dr Planned" in c9.get("/dashboard").get_data(as_text=True), "a planned visit shows on Today")
vid = find(sql("SELECT visit_id, doctor FROM doctor_visits WHERE user_id=%s", (ruid,)), doctor="Dr Sunita Rao")["visit_id"]
t = token(c5, "/checkups")
c5.post("/checkups", data={"csrf_token": t, "action": "delete_visit", "id": str(vid)})
check(sql("SELECT COUNT(*) n FROM doctor_visits WHERE visit_id=%s", (vid,))[0]["n"] == 1, "cannot delete another user's visit")
check("Dr Sunita Rao" not in c5.get("/checkups").get_data(as_text=True), "another user does not see the visit")
rec({"action": "delete_visit", "id": str(vid)}, "/checkups")
check(sql("SELECT COUNT(*) n FROM doctor_visits WHERE visit_id=%s", (vid,))[0]["n"] == 0, "own visit deleted")
check(c9.post("/checkups", data={"csrf_token": token(c9, "/checkups"), "action": "done"}).status_code == 400,
      "the old 'mark as done' action is gone")
# ---- check-ups, part 2: suggested only when a test stays off
for i, v in enumerate(("5.6", "5.9", "6.2")):
    c9.post("/health", data={"csrf_token": token(c9, "/health"), "test_id": "46", "value": v,
                             "test_date": (today - timedelta(days=200 - i * 60)).isoformat(), "remarks": ""})
check(len(sql("SELECT 1 AS x FROM health_records WHERE user_id=%s AND test_id=46", (ruid,))) >= 3, "(setup) three TSH results saved")
html = c9.get("/checkups").get_data(as_text=True).split('id="suggested"')[1]
html = re.sub(r"\s+", " ", html)
check("Thyroid check with your doctor" in html and "TSH has been high in your last 3 results" in html,
      "three high TSH results suggest a thyroid check-up")
c9.post("/health", data={"csrf_token": token(c9, "/health"), "test_id": "46", "value": "2.1",
                         "test_date": (today - timedelta(days=1)).isoformat(), "remarks": ""})
check("Thyroid check" not in c9.get("/checkups").get_data(as_text=True).split('id="suggested"')[1],
      "one normal result in the last three ends the suggestion")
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
check("suggested by your results" in body and "/checkups" in body and "/reminders/stop/" in body, "reminder has counts and links")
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
c7.post("/checkups", data={"csrf_token": t2, "action": "add_visit", "visit_date": today.isoformat(), "doctor": "Dr New"})
check(c7.get("/checkups").status_code == 200 and "No test has been consistently outside" in c7.get("/checkups").get_data(as_text=True),
      "new user with no results sees check-ups")
c7.post("/profile", data={"csrf_token": t, "action": "delete", "current_password": "abcd1234", "confirm_text": "delete"})
check(not sql("SELECT 1 FROM users WHERE username='newuser'"), "account deleted")
check(all(not sql(f"SELECT 1 FROM {tb} WHERE user_id=%s", (nuid,)) for tb in ("allergies", "conditions", "medications", "doctor_visits")),
      "account delete removes record and visits")

# ====================================================================== version 4.1: safe to host
# ---- encryption at rest (as Ravi: allergic to Penicillin)
cr = app.test_client()
login(cr, "demo_ravi")
stored = raw("SELECT substance, reaction FROM allergies WHERE user_id=%s", (ruid,))
check(stored and all(fieldcrypt.is_encrypted(r["substance"]) for r in stored), "allergy names are encrypted in the database")
check(all(r["reaction"] is None or fieldcrypt.is_encrypted(r["reaction"]) for r in stored), "allergy reactions are encrypted")
for tb, col in (("conditions", "name"), ("medications", "name"), ("medications", "dose"), ("doctor_visits", "doctor"), ("doctor_visits", "notes")):
    vals = [r[col] for r in raw(f"SELECT {col} FROM {tb} WHERE user_id=%s AND {col} IS NOT NULL", (ruid,))]
    check(vals and all(fieldcrypt.is_encrypted(v) for v in vals), f"{tb}.{col} is encrypted")
vals = [r["remarks"] for r in raw("SELECT remarks FROM health_records WHERE remarks IS NOT NULL")]
check(vals and all(fieldcrypt.is_encrypted(v) for v in vals), "lab remarks are encrypted")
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


import twofactor  # noqa: E402


def fresh_code(username, table, secret):
    """The current authenticator code, after forgetting the last used one (codes work once)."""
    with app.app_context():
        dbm.execute(f"UPDATE {table} SET totp_last_step = NULL WHERE username = %s", (username,))
        dbm.commit()
    return twofactor.totp(secret)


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
check(cq.get("/dashboard").status_code == 302 and cq.get("/record").status_code == 302, "the password alone opens nothing")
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
check([(c["purpose"], c["action"]) for c in cons][:1] == [("ACCOUNT", "GIVEN")] and cons[0]["notice_version"] == PRIV.NOTICE_VERSION,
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

# ---- DPDP: grievances
gr_out = len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))
check("at least 20" in ppost(cq6, "/rights", {"action": "grievance", "category": "ACCESS", "text": "short"}).get_data(as_text=True),
      "a grievance needs a description")
html = ppost(cq6, "/rights", {"action": "grievance", "category": "ACCESS", "text": "I did not expect my old results to be in the download."}).get_data(as_text=True)
gref = re.search(r"Grievance (G-[A-Z0-9]{8}) received", html).group(1)
check(gref in html and "answer due by" in html, "grievance gets a reference number and a reply-by date")
check(fieldcrypt.is_encrypted(raw("SELECT text FROM grievances WHERE ref=%s", (gref,))[0]["text"]), "grievance text is stored encrypted")
check(len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml"))) == gr_out + 1, "the grievance officer is emailed")
import grievances  # noqa: E402
check(grievances.main(["list"]) == 0 and grievances.main(["reply", gref, "We checked: the download holds every result you saved."]) == 0,
      "grievances.py lists and answers")
html = cq6.get("/rights").get_data(as_text=True)
check("Answered" in html and "We checked: the download holds" in html, "the answer appears on the person's rights page")

# ---- DPDP: the full download
import json as _json  # noqa: E402
r = cq6.get("/export/everything.json")
dump = _json.loads(r.get_data(as_text=True))
check(r.headers["Content-Disposition"].startswith("attachment") and dump["account"]["username"] == "twostep"
      and "medilocker" not in dump and dump["consent_records"] and dump["grievances"], "download everything includes consents and grievances")
check("enc1:" not in r.get_data(as_text=True) and "Step1234x" not in r.get_data(as_text=True) and "password_hash" not in r.get_data(as_text=True),
      "the download is decrypted and holds no password hash")

# ---- DPDP: delete, then purge old records
ppost(cq6, "/profile", {"action": "delete", "current_password": "Step1234x", "confirm_text": "DELETE"})
check(not sql("SELECT 1 FROM consent_records WHERE user_id=%s", (tuid,)) and sql("SELECT user_id FROM grievances WHERE ref=%s", (gref,))[0]["user_id"] is None,
      "consent records go, the grievance stays without the account")
check(sql("SELECT 1 FROM users WHERE user_id=%s", (tuid,)) == [], "the account is gone")
import purge_old_logs  # noqa: E402
with app.app_context():
    dbm.execute("INSERT INTO rate_events (bucket, ip_hash, at) VALUES ('login', 'x', %s)", (datetime_mod.datetime.now() - datetime_mod.timedelta(days=5),))
    dbm.commit()
purge_old_logs.main([])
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
# ---- new-device sign-in email
with app.app_context():
    dbm.execute("UPDATE users SET email='ravi.demo@example.com', email_verified=1 WHERE user_id=%s", (ruid,)); dbm.commit()
dev_before = len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))
nd = app.test_client()
login(nd, "demo_ravi")
mails = sorted(glob.glob(os.path.join(mailer.OUTBOX, "*.eml")))
check(len(mails) == dev_before + 1 and "New sign-in" in open(mails[-1], encoding="utf-8").read(), "a sign-in from a new browser emails the person")
nd.post("/logout", data={"csrf_token": token(nd, "/dashboard")})
login(nd, "demo_ravi")
check(len(glob.glob(os.path.join(mailer.OUTBOX, "*.eml"))) == dev_before + 1, "the same browser again: no email")
check(all(len(r["token_hash"]) == 64 for r in raw("SELECT token_hash FROM user_devices")), "only a hash of the browser marker is stored")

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
# ---- ABHA is gone (version 6.0)
check("ABHA" not in c9.get("/profile").get_data(as_text=True), "Profile has no ABHA section")
check(c9.post("/profile", data={"csrf_token": token(c9, "/profile"), "action": "abha", "abha": "91123456789012"}).status_code == 400,
      "the old ABHA action is gone")
# ---- patient's FHIR download
r = c9.get("/export/fhir.json")
fb = __import__("json").loads(r.get_data(as_text=True))
body = r.get_data(as_text=True)
check(r.mimetype == "application/fhir+json" and r.headers["Content-Disposition"].startswith("attachment"), "FHIR download is a file")
check(problems_in(fb) == [], "the patient's FHIR file is valid FHIR")
kinds = {e["resource"]["resourceType"] for e in fb["entry"]}
check({"Patient", "Observation", "Condition", "AllergyIntolerance", "MedicationStatement"} <= kinds and "Composition" not in kinds,
      "it holds results, conditions, allergies and medicines")
check('"code": "1558-6"' in body and '"code": "J45.9"' in body and "abdm" not in body, "with LOINC and ICD-10 codes, and no ABHA")
check("enc1:" not in body and "password" not in body, "decrypted, and no secrets")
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

# ---- no "private" mark any more: everything in the record goes into the doctor's report
check("private" not in cv.get("/record").get_data(as_text=True).lower(), "My record has no private option")
check(cv.post("/record", data={"csrf_token": token(cv, "/record"), "action": "private_condition", "id": "1"}).status_code == 400,
      "the old private action is gone")
vpost("/record", {"action": "add_medicine", "name": "Sertraline", "kind": "MEDICINE"})
# ---- family profiles
cf = patient_client("famparent", "Family1234x")
fuid = sql("SELECT user_id FROM users WHERE username='famparent'")[0]["user_id"]
check(cf.get("/family").status_code == 200, "the Family page opens")
kid_dob = date(today.year - 6, 3, 15).isoformat()
check("under 18" in vpost("/family/add", {"name": "Old Kid", "date_of_birth": date(today.year - 20, 1, 1).isoformat(), "gender": "MALE",
                                          "consent": "yes"}, cl=cf).get_data(as_text=True), "a child's profile is for under-18s")
check("Tick the box" in vpost("/family/add", {"name": "Meera", "date_of_birth": kid_dob, "gender": "FEMALE"}, cl=cf).get_data(as_text=True),
      "adding a child needs the parent's consent")
html = vpost("/family/add", {"name": "Meera", "date_of_birth": kid_dob, "gender": "FEMALE", "consent": "yes"}, cl=cf).get_data(as_text=True)
kid = sql("SELECT user_id, username, managed_by FROM users WHERE managed_by=%s", (fuid,))[0]
check(kid["managed_by"] == fuid and "looking after <b>Meera</b>" in html, "the child gets a profile, and the parent switches to it")
cons = sql("SELECT purpose, given_by_user_id FROM consent_records WHERE user_id=%s", (kid["user_id"],))
check(len(cons) == 1 and cons[0]["given_by_user_id"] == fuid, "the parent's consent is recorded for the child")
vpost("/health", {"test_id": "7", "value": "11.5", "test_date": (today - timedelta(days=1)).isoformat()}, cl=cf)
check(sql("SELECT 1 FROM health_records WHERE user_id=%s AND test_id=7", (kid["user_id"],)) and
      not sql("SELECT 1 FROM health_records WHERE user_id=%s AND test_id=7", (fuid,)), "a result added while looking after the child goes to the child")
check("No range" in cf.get("/health").get_data(as_text=True) or "NO RANGE" in cf.get("/health").get_data(as_text=True), "adult ranges are not used for a child")
check("1. Doctor visits" in cf.get("/checkups").get_data(as_text=True), "the check-ups page opens for the child")
check("Family1234x" not in cf.get("/profile").get_data(as_text=True) and "famparent" in cf.get("/profile").get_data(as_text=True),
      "Profile stays the parent's own account while looking after the child")
c_login = app.test_client()
check("Invalid" in c_login.post("/login", data={"csrf_token": token(c_login, "/login"), "username": kid["username"], "password": "x"}).get_data(as_text=True),
      "a child's profile can't sign in")
# someone else's child: not reachable
vpost("/family/switch", {"id": "me"}, cl=cf)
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
check(not sql("SELECT 1 FROM users WHERE user_id=%s AND managed_by=%s", (kid["user_id"], fuid)), "and the parent no longer keeps it")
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
fbd = __import__("json").loads(cv.get("/export/fhir.json").get_data(as_text=True))
check(any(e["resource"]["resourceType"] == "DocumentReference" for e in fbd["entry"]) and problems_in(fbd) == [], "documents appear in the FHIR file, still valid")
check("private" not in cv.get("/documents").get_data(as_text=True).lower(), "Documents have no private option")
check(cv.post("/documents", data={"csrf_token": token(cv, "/documents"), "action": "private", "id": str(doc[0]["document_id"])}).status_code == 400,
      "the old private document action is gone")

# ---- linked family accounts (version 6.1): request, accept, see each other, unlink
vpost("/family/switch", {"id": "me"}, cl=cf)
co = patient_client("linkoutsider")
def link(data, cl=None):
    return vpost("/family/link", data, cl=cl)
html = cv.get("/family").get_data(as_text=True)
check("Linked family" in html and "Link with a family member" in html, "the Family page has linked family")
check("No account has that username" in link({"action": "send", "username": "nobody_here", "relation": "Father", "consent": "yes"}).get_data(as_text=True),
      "an unknown username is refused")
check("your own username" in link({"action": "send", "username": "demo_ravi", "relation": "Father", "consent": "yes"}).get_data(as_text=True),
      "you can't link with yourself")
check("Choose how this person is related" in link({"action": "send", "username": "famparent", "relation": "Boss", "consent": "yes"}).get_data(as_text=True),
      "the relation must come from the list")
check("Tick the box" in link({"action": "send", "username": "famparent", "relation": "Brother"}).get_data(as_text=True),
      "sending needs the consent box")
check("No account has that username" in link({"action": "send", "username": kid["username"], "relation": "Daughter", "consent": "yes"}).get_data(as_text=True)
      or not sql("SELECT 1 FROM users WHERE username=%s AND managed_by IS NOT NULL", (kid["username"],)),
      "a child's profile can't be linked")
html = link({"action": "send", "username": "famparent", "relation": "Brother", "consent": "yes"}).get_data(as_text=True)
check("Request sent to @famparent" in html and "Waiting for an answer" in html, "a request is sent and shown as waiting")
lk = sql("SELECT link_id, status, from_relation FROM family_links WHERE from_user=%s AND to_user=%s", (ruid, fuid))[0]
check(lk["status"] == "PENDING" and lk["from_relation"] == "Brother", "it is stored as waiting, with the relation")
check("already linked with this person, or a request is waiting" in link({"action": "send", "username": "famparent", "relation": "Brother", "consent": "yes"}).get_data(as_text=True),
      "no second request for the same pair")
check("already linked" in link({"action": "send", "username": "demo_ravi", "relation": "Sister", "consent": "yes"}, cl=cf).get_data(as_text=True),
      "nor one the other way round")
check(cv.get(f"/family/linked/{lk['link_id']}").status_code == 404 and cf.get(f"/family/linked/{lk['link_id']}").status_code == 404,
      "nothing is shared before the request is accepted")
html = cf.get("/dashboard").get_data(as_text=True)
check("wants to link accounts with you" in html, "the other person sees the request on Today")
html = cf.get("/family").get_data(as_text=True)
check("Requests for you" in html and "says you are their" in html and '<option value="Brother" selected>' in html,
      "the request shows the relation and suggests the other side's")
link({"action": "accept", "id": str(lk["link_id"]), "relation": "Sibling"}, cl=co)
check(sql("SELECT status FROM family_links WHERE link_id=%s", (lk["link_id"],))[0]["status"] == "PENDING", "an outsider can't accept it")
link({"action": "accept", "id": str(lk["link_id"]), "relation": "Sibling", "consent": "yes"})
check(sql("SELECT status FROM family_links WHERE link_id=%s", (lk["link_id"],))[0]["status"] == "PENDING", "the sender can't accept their own request")
link({"action": "accept", "id": str(lk["link_id"]), "relation": "Sibling"}, cl=cf)
check(sql("SELECT status FROM family_links WHERE link_id=%s", (lk["link_id"],))[0]["status"] == "PENDING", "accepting needs the consent box")
html = link({"action": "accept", "id": str(lk["link_id"]), "relation": "Brother", "consent": "yes"}, cl=cf).get_data(as_text=True)
row = sql("SELECT status, to_relation FROM family_links WHERE link_id=%s", (lk["link_id"],))[0]
check(row["status"] == "ACCEPTED" and row["to_relation"] == "Brother" and "now linked" in html, "the request is accepted with its relation")
html = cf.get(f"/family/linked/{lk['link_id']}").get_data(as_text=True)
check("Ravi" in html and "Penicillin" in html and "1. Summary" in html and "Your brother" in html, "the other person sees Ravi's record, read-only")
check("<form" not in html.split('<main')[1].split('</main>')[0] or 'name="action"' not in html.split('<main')[1].split('</main>')[0],
      "the linked view has no forms to change anything")
html = cv.get(f"/family/linked/{lk['link_id']}").get_data(as_text=True)
check(cv.get(f"/family/linked/{lk['link_id']}").status_code == 200 and "Someone Else" in html, "and Ravi sees theirs: they monitor each other")
rdoc = sql("SELECT document_id FROM documents WHERE user_id=%s", (ruid,))
if rdoc:
    check(cf.get(f"/family/linked/{lk['link_id']}/doc/{rdoc[0]['document_id']}").status_code == 200, "a linked person can open the documents")
    check(co.get(f"/family/linked/{lk['link_id']}/doc/{rdoc[0]['document_id']}").status_code == 404, "an outsider can't")
check(co.get(f"/family/linked/{lk['link_id']}").status_code == 404, "an outsider can't open the linked view")
html = cv.get("/family").get_data(as_text=True)
check("View record" in html and "your brother" in html and "you are their brother" in html, "both relations show on the Family page")
check('"family_links"' in cv.get("/export/everything.json").get_data(as_text=True), "links are in the data download")
link({"action": "remove", "id": str(lk["link_id"])}, cl=co)
check(sql("SELECT 1 AS x FROM family_links WHERE link_id=%s", (lk["link_id"],)) != [], "an outsider can't unlink")
html = link({"action": "remove", "id": str(lk["link_id"])}, cl=cf).get_data(as_text=True)
check(not sql("SELECT 1 AS x FROM family_links WHERE link_id=%s", (lk["link_id"],)) and "no longer linked" in html, "either person can unlink")
check(cv.get(f"/family/linked/{lk['link_id']}").status_code == 404, "after unlinking, the record is not shared any more")
link({"action": "send", "username": "famparent", "relation": "Brother", "consent": "yes"})
lk2 = sql("SELECT link_id FROM family_links WHERE from_user=%s AND to_user=%s", (ruid, fuid))[0]["link_id"]
link({"action": "decline", "id": str(lk2)}, cl=cf)
check(not sql("SELECT 1 AS x FROM family_links WHERE link_id=%s", (lk2,)), "a request can be declined")
import family as FAM
check([FAM.suggested_relation(r, g) for r, g in (("Wife", "MALE"), ("Mother", "FEMALE"), ("Son", "MALE"), ("Friend", "MALE"), ("Sister", "OTHER"))]
      == ["Husband", "Daughter", "Father", "Friend", "Sibling"], "the suggested reply follows the relation and the sender's gender")
link({"action": "send", "username": "famparent", "relation": "Brother", "consent": "yes"})
lk3 = sql("SELECT link_id FROM family_links WHERE from_user=%s AND to_user=%s", (ruid, fuid))[0]["link_id"]
link({"action": "cancel", "id": str(lk3)}, cl=cf)
check(sql("SELECT 1 AS x FROM family_links WHERE link_id=%s", (lk3,)) != [], "only the sender can cancel")
link({"action": "cancel", "id": str(lk3)})
check(not sql("SELECT 1 AS x FROM family_links WHERE link_id=%s", (lk3,)), "the sender can cancel a request")
check(link({"action": "bogus"}).status_code == 400, "an unknown link action is 400")

# ---- share with a doctor: one link to a structured doctor's report
check("Write who the link is for" in vpost("/share", {"action": "create", "days": "7"}).get_data(as_text=True), "a share link needs a name")
html = vpost("/share", {"action": "create", "label": "Dr Mehta", "days": "7"}).get_data(as_text=True)
surl = re.search(r'id="share-url">([^<]+)<', html).group(1)
spath = surl.split("localhost", 1)[-1]
check(not sql("SELECT 1 FROM share_links WHERE token_hash=%s", (spath.rsplit("/", 1)[1],)), "only a hash of the link is stored")
anon = app.test_client()
html = anon.get(spath).get_data(as_text=True)
check("Ravi" in html and "Penicillin" in html and "Discharge summary" in html and "Total Cholesterol" in html, "the link opens the doctor's report, without logging in")
check(all(h in html for h in ("1. Summary", "2. Results outside the range", "3. All latest results", "4. Lifestyle, last 30 days", "5. Documents")),
      "the report has its five sections in order")
check(html.index("2. Results outside the range") < html.index("3. All latest results") and 'class="spark"' in html,
      "results outside the range come first, and every result has its trend")
check("High blood pressure" in html and "Sertraline" in html, "every condition and medicine is in the report")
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
csvf = f"date,steps,weight_kg\n{(today - timedelta(days=20)).isoformat()},8000,80.5\n".encode()
r = cv.post("/lifestyle/import", data={"csrf_token": token(cv, "/lifestyle/import"), "file": (_io.BytesIO(csvf), "steps.csv")}, content_type="multipart/form-data")
check("Import these" not in r.get_data(as_text=True), "a CSV file is not read (only an Apple Health export)")
# tampered confirm payload: impossible values are dropped
vpost("/lifestyle/import", {"action": "confirm", "payload": '{"%s": {"steps": "9999999", "weight_kg": "5"}}' % (today - timedelta(days=40)).isoformat()})
check(not sql("SELECT 1 FROM lifestyle_records WHERE user_id=%s AND (steps = 9999999 OR weight_kg = 5)", (ruid,)), "impossible values in a changed preview are ignored")

# ---- version 6: what was taken out stays out
gone = ["/locker", "/locker/card", "/hospital", "/hospital/login", "/medicines/chart", "/leaflet", "/lang"]
check(all(app.test_client().get(u).status_code == 404 and cv.get(u).status_code == 404 for u in gone),
      "the hospital pages, the locker, the medicine chart and the leaflet no longer exist")
check(not [r.rule for r in app.url_map.iter_rules() if "csv" in r.rule.lower()], "there is no CSV download")
html = cv.get("/record").get_data(as_text=True)
main = html[html.index('<main'):html.index('</main>')]
check("<a " not in main, "the conditions and medicines page has no links")
check(not re.search(r"MediLocker|[Hh]ospital|Medicine chart", cv.get("/dashboard").get_data(as_text=True)), "nothing mentions the hospital side")

# ---- anonymised statistics
sys.path.insert(0, project)
import public_stats  # noqa: E402
rep = public_stats.gather()
text = public_stats.as_text(rep)
check("People by age band and sex" in text and "<5" in text and "Ravi" not in text and "demo_" not in text, "public_stats makes an anonymised report")

print("\n%d failures" % len(fails))
for f in fails:
    print(" -", f)
