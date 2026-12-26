"""Security test: tries to break into the app the way an attacker would (version 4.1).

    python dev/attack_suite.py               SQLite stand-in, fresh database every run (no MySQL needed)

Against real MySQL, on a throwaway database only (never the real 'healthcare' one):
    $env:TARGET_DB="healthcare_test"; python dev/run_sql.py sql/01_schema.sql sql/02_reference_data.sql
    $env:DB_NAME="healthcare_test"; python dev/attack_suite.py
    python dev/run_sql.py --raw dev/drop_test.sql

Every route is found from the app itself (app.url_map), so a route added later is tested
automatically. A finding prints FAIL; the script ends with the number of findings.
This is an automated first pass, not a replacement for an independent penetration test.
"""
import glob
import os
import re
import sys
import tempfile
import zipfile

sp = os.path.dirname(os.path.abspath(__file__))
project = os.path.abspath(os.path.join(sp, "..", "HealthPortfolio"))
SQLITE = os.environ.get("DB_NAME") != "healthcare_test"
if not SQLITE:
    sys.path.insert(0, project)
    os.chdir(project)
    import seed_demo
    seed_demo.main()
else:
    dbfile = os.path.join(tempfile.gettempdir(), "health_portfolio_attack.db")
    for f in glob.glob(dbfile + "*"):
        os.remove(f)
    sys.argv = ["x", project, dbfile]
    exec(open(os.path.join(sp, "run_sqlite.py"), encoding="utf-8").read())

from app import app  # noqa: E402
import db as dbm  # noqa: E402
import mailer  # noqa: E402

app.config["TESTING"] = True
mailer.OUTBOX = tempfile.mkdtemp(prefix="hp_attack_outbox_")
findings, passes = [], [0]


def check(ok, label):
    if ok:
        passes[0] += 1
    else:
        findings.append(label)
        print("FAIL", label)


def sql(q, args=()):
    with app.app_context():
        return dbm.query(q, args)


def run(q, args=()):
    with app.app_context():
        dbm.execute(q, args)
        dbm.commit()


def token(c, url):
    html = c.get(url, follow_redirects=True).get_data(as_text=True)
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def patient(user, pw="Demo1234"):
    c = app.test_client()
    c.post("/login", data={"csrf_token": token(c, "/login"), "username": user, "password": pw})
    return c


def post(c, url, data, page=None, follow=False):
    return c.post(url, data=dict({"csrf_token": token(c, page or url)}, **data), follow_redirects=follow)


rules = [r for r in app.url_map.iter_rules() if r.endpoint != "static"]
PUBLIC = {"home", "login", "register", "forgot_password", "recovery_code_page", "login_code", "privacy_notice", "manifest",
          "service_worker", "offline", "healthz", "verify_email", "stop_reminders",
          "fam.claim", "share.view", "share.view_document"}   # public by design


def concrete(rule, ids=None):
    """A URL for a rule, with made-up values for its parts (<int:x> -> 1, <token> -> x)."""
    url = rule.rule
    for name in rule.arguments:
        url = re.sub(r"<(?:[a-z]+:)?" + name + ">", str((ids or {}).get(name, 1)) if "int" in str(rule._converters.get(name)).lower() or name.endswith("_id") else "x", url)
    return url


ravi = sql("SELECT user_id FROM users WHERE username = 'demo_ravi'")[0]
asha = sql("SELECT user_id FROM users WHERE username = 'demo_asha'")[0]

# =========================================================== 1. who may open what
anon = app.test_client()
for r in rules:
    if "GET" in r.methods:
        resp = anon.get(concrete(r))
        if r.endpoint in PUBLIC:
            check(resp.status_code in (200, 302, 400, 404), f"public page {r.rule} works ({resp.status_code})")
        else:
            loc = resp.headers.get("Location", "")
            check(resp.status_code == 302 and ("/login" in loc), f"anonymous visitor is sent to log in: GET {r.rule} ({resp.status_code})")
    if "POST" in r.methods and r.endpoint not in PUBLIC:
        resp = anon.post(concrete(r), data={"csrf_token": token(anon, "/login")})
        check(resp.status_code in (302, 400, 403), f"anonymous POST refused: {r.rule} ({resp.status_code})")

pat = patient("demo_asha")

# =========================================================== 2. CSRF on every form
for who, cl in (("patient", pat),):
    for r in rules:
        if "POST" not in r.methods:
            continue
        for bad in ({}, {"csrf_token": "forged"}):
            resp = cl.post(concrete(r), data=bad)
            check(resp.status_code == 400, f"{who}: POST {r.rule} without a valid CSRF token is refused ({resp.status_code})")

# =========================================================== 3. other people's data (IDOR)
mal = app.test_client()
mal.post("/register", data={"csrf_token": token(mal, "/register"), "username": "mallory", "name": "Mallory", "password": "Mallory123",
                            "confirm_password": "Mallory123", "date_of_birth": "1990-01-01", "gender": "OTHER",
                            "activity_level": "Light", "height_cm": "", "weight_kg": "", "consent": "yes"})
mal = patient("mallory", "Mallory123")
rec = sql("SELECT record_id FROM health_records WHERE user_id = %s", (ravi["user_id"],))[0]["record_id"]
check(mal.get(f"/health/{rec}/edit").status_code == 404, "can't open someone else's result")
post(mal, f"/health/{rec}/delete", {}, page="/health")
check(sql("SELECT 1 AS x FROM health_records WHERE record_id = %s", (rec,)) != [], "can't delete someone else's result")
cond = sql("SELECT condition_id FROM conditions WHERE user_id = %s", (ravi["user_id"],))[0]["condition_id"]
for action in ("delete_condition", "toggle_condition"):
    before = sql("SELECT is_active FROM conditions WHERE condition_id = %s", (cond,))
    post(mal, "/record", {"action": action, "id": str(cond)})
    check(sql("SELECT is_active FROM conditions WHERE condition_id = %s", (cond,)) == before, f"can't {action} someone else's condition")
alert = sql("SELECT alert_id FROM health_alerts WHERE user_id = %s AND is_resolved = FALSE", (ravi["user_id"],))
if alert:
    post(mal, f"/alerts/{alert[0]['alert_id']}/resolve", {}, page="/alerts")
    check(not sql("SELECT is_resolved FROM health_alerts WHERE alert_id = %s", (alert[0]["alert_id"],))[0]["is_resolved"],
          "can't resolve someone else's alert")
life = sql("SELECT lifestyle_id FROM lifestyle_records WHERE user_id = %s", (ravi["user_id"],))[0]["lifestyle_id"]
post(mal, f"/lifestyle/{life}/delete", {}, page="/lifestyle")
check(sql("SELECT 1 AS x FROM lifestyle_records WHERE lifestyle_id = %s", (life,)) != [], "can't delete someone else's lifestyle entry")
chk = sql("SELECT visit_id FROM doctor_visits WHERE user_id = %s", (ravi["user_id"],))[0]["visit_id"]
post(mal, "/checkups", {"action": "delete_visit", "id": str(chk)})
check(sql("SELECT 1 AS x FROM doctor_visits WHERE visit_id = %s", (chk,)) != [], "can't delete someone else's doctor visit")
pat_r = patient("demo_ravi")

# =========================================================== documents, report links, family
import io as _io  # noqa: E402
pdf = b"%PDF-1.4\n%%EOF"
pat_r.post("/documents", data={"csrf_token": token(pat_r, "/documents"), "action": "upload", "title": "Ravi's scan", "category": "imaging",
                                "file": (_io.BytesIO(pdf), "scan.pdf")}, content_type="multipart/form-data")
rdoc = sql("SELECT document_id FROM documents WHERE user_id = %s", (ravi["user_id"],))[0]["document_id"]
check(mal.get(f"/documents/{rdoc}").status_code == 404, "can't download someone else's document")
post(mal, "/documents", {"action": "delete", "id": str(rdoc)})
check(sql("SELECT 1 AS x FROM documents WHERE document_id = %s", (rdoc,)) != [], "can't delete someone else's document")
for name, data in (("evil.html.pdf", b"<script>alert(1)</script>"), ("x.png", b"GIF89a"), ("big.pdf", b"%PDF-" + b"0" * (7 * 1024 * 1024))):
    r = mal.post("/documents", data={"csrf_token": token(mal, "/documents"), "action": "upload", "title": "x", "category": "other",
                                     "file": (_io.BytesIO(data), name)}, content_type="multipart/form-data")
    check(r.status_code in (200, 413) and not sql("SELECT 1 AS x FROM documents WHERE user_id = (SELECT user_id FROM users WHERE username = 'mallory')"),
          f"a disguised or oversized upload is refused ({name})")
# doctor's report links
post(pat_r, "/share", {"action": "create", "label": "Dr X", "days": "1"})
link = sql("SELECT link_id FROM share_links WHERE user_id = %s", (ravi["user_id"],))[0]["link_id"]
post(mal, "/share", {"action": "end", "id": str(link)})
check(sql("SELECT revoked_at FROM share_links WHERE link_id = %s", (link,))[0]["revoked_at"] is None, "can't end someone else's share link")
check(app.test_client().get("/s/" + "A" * 32).status_code == 404, "a guessed share link shows nothing")
check("Ravi" not in mal.get("/share").get_data(as_text=True), "someone else's links are not listed")
# family: someone else's child
famp = app.test_client()
famp.post("/register", data={"csrf_token": token(famp, "/register"), "username": "famowner", "name": "Fam Owner", "password": "Famowner123",
                             "confirm_password": "Famowner123", "date_of_birth": "1985-01-01", "gender": "FEMALE", "activity_level": "Light",
                             "height_cm": "", "weight_kg": "", "consent": "yes"})
famp = patient("famowner", "Famowner123")
post(famp, "/family/add", {"name": "Kiddo", "date_of_birth": "2020-02-02", "gender": "MALE", "consent": "yes"}, page="/family")
kid = sql("SELECT user_id FROM users WHERE managed_by = (SELECT user_id FROM users WHERE username = 'famowner')")[0]["user_id"]
check(post(mal, "/family/switch", {"id": str(kid)}, page="/family").status_code == 404, "can't switch to someone else's child")
check(post(mal, "/family/delete", {"id": str(kid), "current_password": "Mallory123"}, page="/family").status_code == 404, "can't delete someone else's child")
check(post(mal, "/family/handover", {"id": str(kid)}, page="/family").status_code == 404, "can't make a handover code for someone else's child")
with mal.session_transaction() as s:
    s["acting_for"] = kid
check("Kiddo" not in mal.get("/dashboard", follow_redirects=True).get_data(as_text=True), "a forged 'acting for' in the cookie is refused")
check(app.test_client().post("/claim", data={"csrf_token": token(app.test_client(), "/claim"), "code": "x", "username": "x1", "password": "x"}).status_code in (200, 400),
      "the claim page refuses junk")
kid_user = sql("SELECT username FROM users WHERE user_id = %s", (kid,))[0]["username"]
c = app.test_client()
check("Invalid" in c.post("/login", data={"csrf_token": token(c, "/login"), "username": kid_user, "password": "anything1"}).get_data(as_text=True),
      "a child's profile can't be signed in to")
# the phone import confirm can't write into another person's record
post(mal, "/lifestyle/import", {"action": "confirm", "payload": '{"2026-12-01": {"steps": "5000"}}'}, page="/lifestyle/import")
check(not sql("SELECT 1 AS x FROM lifestyle_records WHERE user_id = %s AND steps = 5000 AND record_date = '2026-12-01'", (ravi["user_id"],)),
      "an import only ever writes to the person's own record")

# =========================================================== 4. injection
payloads = ["' OR '1'='1", "x'); DROP TABLE users; --", "<script>alert(1)</script>", "\"><img src=x onerror=alert(1)>",
            "{{7*7}}", "=HYPERLINK(\"http://evil.example\")"]
for p in payloads:
    check(post(app.test_client(), "/login", {"username": p, "password": p}, page="/login").status_code == 200, f"login survives {p!r}")
for p in payloads:
    post(mal, "/record", {"action": "add_condition", "name": p})
html = mal.get("/record").get_data(as_text=True)
check("<script>alert(1)</script>" not in html and "&lt;script&gt;" in html, "script in a condition name is shown as text")
check("<img src=x onerror" not in html, "HTML in a condition name is shown as text")
check("49" not in re.findall(r"Condition[^<]*", html) and "{{7*7}}" in html, "template syntax is not run")
check(sql("SELECT COUNT(*) AS n FROM users")[0]["n"] >= 3, "the users table is still there")
check(mal.get("/export/record.csv").status_code == 404, "there are no CSV downloads to carry a spreadsheet formula")
for p in payloads[:2]:
    check(post(pat, "/share", {"action": "create", "label": p, "days": "1"}).status_code in (200, 302), f"the report link form survives {p!r}")
check("<script>alert(1)</script>" not in pat.get("/share").get_data(as_text=True), "a script in a link's name is shown as text")

# =========================================================== 5. redirects and sessions
for evil in ("//evil.example", "https://evil.example", "/\\evil.example", "http:/evil.example", "\\\\evil.example"):
    c = app.test_client()
    r = c.post(f"/login?next={evil}", data={"csrf_token": token(c, "/login"), "username": "demo_asha", "password": "Demo1234"})
    loc = r.headers.get("Location", "")
    check(r.status_code == 302 and "evil" not in loc, f"no open redirect via next={evil}")
c = app.test_client()
with c.session_transaction() as s:
    s["planted"] = "by an attacker"
    s["user_id"] = asha["user_id"]
check(c.get("/dashboard").status_code == 302, "a forged session without the login marker is refused")
c.post("/login", data={"csrf_token": token(c, "/login"), "username": "demo_asha", "password": "Demo1234"})
with c.session_transaction() as s:
    check("planted" not in s, "login starts a fresh session (no session fixation)")
stolen = app.test_client()
login_c = patient("demo_asha")
cookie = login_c.get_cookie("session").value
login_c.post("/logout", data={"csrf_token": token(login_c, "/dashboard")})
stolen.set_cookie("session", cookie)
check(stolen.get("/dashboard").status_code == 302, "a session cookie copied before logout stops working after logout")
cookie = patient("demo_ravi").get_cookie("session")
check(cookie is not None, "(setup) session cookie set")
r = app.test_client().get("/login")
sc = r.headers.get("Set-Cookie", "") + " ".join(patient("demo_ravi").get("/dashboard").headers.getlist("Set-Cookie"))
c = app.test_client()
r = c.post("/login", data={"csrf_token": token(c, "/login"), "username": "demo_ravi", "password": "Demo1234"})
cookies = " ".join(r.headers.getlist("Set-Cookie"))
check("HttpOnly" in cookies and "SameSite=Lax" in cookies, "session and device cookies are HttpOnly and SameSite")

# =========================================================== 6. headers on every page
pages = ["/", "/login", "/register", "/privacy", "/dashboard", "/record", "/rights", "/share"]
for url in pages:
    r = pat.get(url)
    h = r.headers
    check("default-src 'self'" in h.get("Content-Security-Policy", "") and "frame-ancestors 'none'" in h.get("Content-Security-Policy", ""),
          f"CSP on {url}")
    check(h.get("X-Frame-Options") == "DENY" and h.get("X-Content-Type-Options") == "nosniff", f"framing and sniffing blocked on {url}")
    check(h.get("Cache-Control") == "no-store", f"{url} is not cached")
for url in ("/nope", "/health/999999/edit"):
    body = pat.get(url).get_data(as_text=True)
    check("Traceback" not in body and "mysql" not in body.lower() and "sqlite" not in body.lower(), f"error page {url} leaks nothing")
big = pat.post("/health/import", data={"csrf_token": token(pat, "/health/import"), "file": (__import__("io").BytesIO(b"0" * (7 * 1024 * 1024)), "x.pdf")},
               content_type="multipart/form-data")
check(big.status_code == 413, "uploads over the size limit are refused")

# =========================================================== 7. sign-in protections
for i in range(5):
    c = app.test_client()
    c.post("/login", data={"csrf_token": token(c, "/login"), "username": "mallory", "password": "wrong" + str(i)})
c = app.test_client()
check("Too many failed attempts" in c.post("/login", data={"csrf_token": token(c, "/login"), "username": "mallory", "password": "Mallory123"}).get_data(as_text=True),
      "5 wrong passwords lock the account, even for the right password")
spray = app.test_client()
spray.environ_base["REMOTE_ADDR"] = "10.66.66.66"
for i in range(21):
    r = spray.post("/login", data={"csrf_token": token(spray, "/login"), "username": f"user{i}", "password": "Password1"})
check("Too many attempts from your network" in r.get_data(as_text=True), "password spraying from one address is stopped")

# =========================================================== 8. data at rest
if SQLITE:
    raw = open(dbfile, "rb").read()
    for word in ("Penicillin", "Amlodipine", "Rash all over the body", "Peanuts"):
        check(word.encode() not in raw, f"'{word}' does not appear anywhere in the database file")
    check(b"Demo1234" not in raw, "no password in the database file")
else:
    with app.app_context():
        cur = dbm.get_db().cursor()
        cur.execute("SELECT substance FROM allergies")
        check(all(v[0].startswith("enc1:") for v in cur.fetchall()), "allergies are encrypted in MySQL")
        cur.close()

# =========================================================== 9. the share zip
zpath = os.path.join(sp, "..", "Health_Portfolio_App.zip")
if os.path.exists(zpath):
    sys.path.insert(0, project)
    import config
    secrets_ = [v for v in (config.DB_PASSWORD, config.SECRET_KEY, *getattr(config, "DATA_KEYS", {}).values()) if v and len(v) >= 8]
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        blob = b"".join(z.read(n) for n in names)
    check(not any(s.encode() in blob for s in secrets_), "the share zip holds none of your real secrets")
    check(not any("backups" in n or n.endswith((".db", ".eml", ".enc")) for n in names), "the share zip holds no database, backup or email")
else:
    print("(no share zip yet: zip check skipped)")

print(f"\n{passes[0]} checks passed, {len(findings)} findings")
for f in findings:
    print(" -", f)
sys.exit(1 if findings else 0)
