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
import twofactor  # noqa: E402

app.config["TESTING"] = True
mailer.OUTBOX = tempfile.mkdtemp(prefix="hp_attack_outbox_")
findings, passes = [], [0]
DEMO_SECRET = "DEMOCITYDEMOCITYDEMOCITYDEMOCITY"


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


def staff(user, pw="Demo1234", code="DEMOCITY"):
    c = app.test_client()
    r = c.post("/hospital/login", data={"csrf_token": token(c, "/hospital/login"), "hospital_code": code, "username": user, "password": pw})
    if r.status_code == 302 and r.headers["Location"].endswith("/login/code"):
        run("UPDATE staff SET totp_last_step = NULL WHERE username = %s", (user,))
        c.post("/hospital/login/code", data={"csrf_token": token(c, "/hospital/login/code"), "code": twofactor.totp(DEMO_SECRET)})
    return c


def post(c, url, data, page=None, follow=False):
    return c.post(url, data=dict({"csrf_token": token(c, page or url)}, **data), follow_redirects=follow)


rules = [r for r in app.url_map.iter_rules() if r.endpoint != "static"]
PUBLIC = {"home", "login", "register", "forgot_password", "recovery_code_page", "login_code", "privacy_notice", "manifest",
          "service_worker", "offline", "healthz", "verify_email", "stop_reminders", "ml.staff_login", "ml.staff_login_code",
          "leaflet", "set_language", "fam.claim", "share.view", "share.view_document"}   # version 5.0: public by design


def concrete(rule, ids=None):
    """A URL for a rule, with made-up values for its parts (<int:x> -> 1, <token> -> x)."""
    url = rule.rule
    for name in rule.arguments:
        url = re.sub(r"<(?:[a-z]+:)?" + name + ">", str((ids or {}).get(name, 1)) if "int" in str(rule._converters.get(name)).lower() or name.endswith("_id") else "x", url)
    return url


ravi = sql("SELECT user_id, locker_id FROM users WHERE username = 'demo_ravi'")[0]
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

pat, doc = patient("demo_asha"), staff("demo_doctor")
for r in rules:
    if "GET" not in r.methods or r.endpoint in PUBLIC:
        continue
    url = concrete(r)
    if r.endpoint.startswith("ml.staff") or r.rule.startswith("/hospital"):
        resp = pat.get(url)
        check(resp.status_code == 302 and "/hospital/login" in resp.headers.get("Location", ""), f"a patient session can't open {r.rule}")
    elif r.rule.startswith(("/locker", "/dashboard", "/health", "/record", "/profile", "/rights", "/export", "/alerts",
                            "/history", "/lifestyle", "/checkups", "/guidance", "/account")):
        resp = doc.get(url)
        check(resp.status_code == 302 and "/login" in resp.headers.get("Location", ""), f"a staff session can't open patient page {r.rule}")

# =========================================================== 2. CSRF on every form
for who, cl in (("patient", pat), ("staff", doc)):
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
chk = sql("SELECT checkup_id FROM checkups_done WHERE user_id = %s", (ravi["user_id"],))[0]["checkup_id"]
post(mal, "/checkups", {"action": "undo", "id": str(chk)})
check(sql("SELECT 1 AS x FROM checkups_done WHERE checkup_id = %s", (chk,)) != [], "can't undo someone else's check-up")
link = sql("SELECT link_id FROM guardian_links WHERE patient_id = %s", (ravi["user_id"],))[0]["link_id"]
post(mal, "/locker", {"action": "end_link", "id": str(link)})
check(sql("SELECT 1 AS x FROM guardian_links WHERE link_id = %s", (link,)) != [], "can't end someone else's guardian link")
post(mal, "/rights", {"action": "nominee", "link_id": str(link)})
check(sql("SELECT nominee_link_id FROM users WHERE username = 'mallory'")[0]["nominee_link_id"] is None, "can't pick someone else's guardian as nominee")
# a hospital request for Ravi: Mallory can't answer it, another hospital can't use it
desk = staff("demo_desk")
r = post(desk, "/hospital/request", {"locker": ravi["locker_id"], "purpose": "consultation", "sections": ["labs"], "hours": "2"}, page="/hospital")
req = int(r.headers["Location"].rsplit("/", 1)[1])
post(mal, "/locker", {"action": "approve", "id": str(req)})
check(sql("SELECT status FROM access_requests WHERE request_id = %s", (req,))[0]["status"] == "PENDING", "can't approve someone else's hospital request")
check(doc.get(f"/hospital/patient/{req}").status_code == 302, "a pending request opens nothing")
check(desk.get(f"/hospital/patient/{req}").status_code == 403, "desk staff can never open a record")
with app.app_context():
    from medilocker import create_hospital
    from fieldcrypt import enc
    from werkzeug.security import generate_password_hash
    h2, _, _ = create_hospital("Rival Hospital", "Pune", "rival_admin", "Rival Admin", code="RIVALHSP", admin_password="Rival1234")
    sid = dbm.insert("""INSERT INTO staff (hospital_id, username, name, role, password_hash, must_change_password, totp_secret)
                        VALUES (%s, 'rival_doc', 'Rival Doc', 'DOCTOR', %s, FALSE, %s)""", (h2, generate_password_hash("Rival1234"), enc(DEMO_SECRET)))
    dbm.insert("INSERT INTO hospital_terms (hospital_id, staff_id, terms_version, accepted_at) VALUES (%s, %s, 1, '2026-12-01 10:00:00')", (h2, sid))
    dbm.commit()
rival = staff("rival_doc", "Rival1234", "RIVALHSP")
pat_r = patient("demo_ravi")
post(pat_r, "/locker", {"action": "approve", "id": str(req)})
check(doc.get(f"/hospital/patient/{req}").status_code == 200, "(setup) the right hospital can open the approved record")
for url in (f"/hospital/patient/{req}", f"/hospital/requests/{req}", f"/hospital/patient/{req}/fhir.json",
            f"/hospital/requests/{req}/consent.json"):
    check(rival.get(url).status_code == 404, f"another hospital can't open {url}")
check(mal.get(f"/locker/requests/{req}/consent.json").status_code == 404, "a patient can't read someone else's consent record")
check(desk.get(f"/hospital/patient/{req}/fhir.json").status_code == 403, "desk staff can't download a record")
fhir_body = mal.get("/export/fhir.json").get_data(as_text=True)
check("Ravi" not in fhir_body and "Penicillin" not in fhir_body, "a patient's FHIR download holds only their own data")
for url, data in ((f"/hospital/patient/{req}/visit", {"visit_date": "2026-12-01", "diagnosis": "x"}),
                  (f"/hospital/patient/{req}/history", {"reporter_type": "PATIENT", "reporter_name": "x", "category": "other", "text": "x"}),
                  (f"/hospital/requests/{req}/code", {"code": "000000"})):
    check(post(rival, url, data, page="/hospital").status_code == 404, f"another hospital can't POST to {url}")
entry = sql("SELECT entry_id FROM reported_history WHERE patient_id = %s", (ravi["user_id"],))[0]["entry_id"]
post(rival, f"/hospital/patient/{req}/history/{entry}/verify", {}, page="/hospital")
check(sql("SELECT verified_by_staff_id FROM reported_history WHERE entry_id = %s", (entry,))[0]["verified_by_staff_id"] != sid,
      "another hospital can't verify history")
rival_admin = staff("rival_admin", "Rival1234", "RIVALHSP")
doc_id = sql("SELECT staff_id FROM staff WHERE username = 'demo_doctor'")[0]["staff_id"]
run("UPDATE staff SET must_change_password = FALSE, totp_secret = %s WHERE username = 'rival_admin'", (enc(DEMO_SECRET),))
rival_admin = staff("rival_admin", "Rival1234", "RIVALHSP")
for action in ("deactivate", "reset", "reset_2fa"):
    post(rival_admin, "/hospital/staff", {"action": action, "id": str(doc_id)})
row = sql("SELECT is_active, must_change_password, totp_secret FROM staff WHERE staff_id = %s", (doc_id,))[0]
check(row["is_active"] and not row["must_change_password"] and row["totp_secret"], "an admin can't change another hospital's staff")

# =========================================================== version 5.0: documents, share links, family, doses
import io as _io  # noqa: E402
pdf = b"%PDF-1.4\n%%EOF"
pat_r.post("/documents", data={"csrf_token": token(pat_r, "/documents"), "action": "upload", "title": "Ravi's scan", "category": "imaging",
                                "file": (_io.BytesIO(pdf), "scan.pdf")}, content_type="multipart/form-data")
rdoc = sql("SELECT document_id FROM documents WHERE user_id = %s", (ravi["user_id"],))[0]["document_id"]
check(mal.get(f"/documents/{rdoc}").status_code == 404, "can't download someone else's document")
for action in ("delete", "private"):
    post(mal, "/documents", {"action": action, "id": str(rdoc)})
check(sql("SELECT is_sensitive FROM documents WHERE document_id = %s", (rdoc,)) == [{"is_sensitive": 0}] or
      sql("SELECT is_sensitive FROM documents WHERE document_id = %s", (rdoc,)) == [{"is_sensitive": False}], "can't delete or change someone else's document")
for name, data in (("evil.html.pdf", b"<script>alert(1)</script>"), ("x.png", b"GIF89a"), ("big.pdf", b"%PDF-" + b"0" * (7 * 1024 * 1024))):
    r = mal.post("/documents", data={"csrf_token": token(mal, "/documents"), "action": "upload", "title": "x", "category": "other",
                                     "file": (_io.BytesIO(data), name)}, content_type="multipart/form-data")
    check(r.status_code in (200, 413) and not sql("SELECT 1 AS x FROM documents WHERE user_id = (SELECT user_id FROM users WHERE username = 'mallory')"),
          f"a disguised or oversized upload is refused ({name})")
check(rival.get(f"/hospital/patient/{req}/doc/{rdoc}").status_code == 404, "another hospital can't download a document")
check(doc.get(f"/hospital/patient/{req}/doc/{rdoc}").status_code in (302, 403), "a request without documents can't download one")
# share links
post(pat_r, "/share", {"action": "create", "label": "Dr X", "days": "1", "sections": ["labs"]})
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
# doses
med = sql("SELECT medication_id FROM medications WHERE user_id = %s", (ravi["user_id"],))[0]["medication_id"]
check(post(mal, "/medicines/dose", {"id": str(med), "slot": "morning"}, page="/dashboard").status_code == 400, "can't tick someone else's medicine dose")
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
    check(post(desk, "/hospital/find", {"locker": p}, page="/hospital/find").status_code == 200, f"hospital lookup survives {p!r}")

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
pages = ["/", "/login", "/register", "/privacy", "/hospital/login", "/dashboard", "/record", "/rights", "/locker"]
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
c = app.test_client()
c.post("/hospital/login", data={"csrf_token": token(c, "/hospital/login"), "hospital_code": "DEMOCITY", "username": "demo_nurse", "password": "Demo1234"})
check(c.get("/hospital").status_code == 302 and c.get("/hospital/find").status_code == 302, "staff password alone opens nothing (two-step can't be skipped)")
code = twofactor.totp(DEMO_SECRET)
run("UPDATE staff SET totp_last_step = NULL WHERE username = 'demo_nurse'")
c.post("/hospital/login/code", data={"csrf_token": token(c, "/hospital/login/code"), "code": code})
c2 = app.test_client()
c2.post("/hospital/login", data={"csrf_token": token(c2, "/hospital/login"), "hospital_code": "DEMOCITY", "username": "demo_nurse", "password": "Demo1234"})
c2.post("/hospital/login/code", data={"csrf_token": token(c2, "/hospital/login/code"), "code": code})
check(c.get("/hospital").status_code == 200 and c2.get("/hospital").status_code == 302, "a sign-in code can't be replayed")
spray = app.test_client()
spray.environ_base["REMOTE_ADDR"] = "10.66.66.66"
for i in range(21):
    r = spray.post("/login", data={"csrf_token": token(spray, "/login"), "username": f"user{i}", "password": "Password1"})
check("Too many attempts from your network" in r.get_data(as_text=True), "password spraying from one address is stopped")

# =========================================================== 8. data at rest
if SQLITE:
    raw = open(dbfile, "rb").read()
    for word in ("Penicillin", "Amlodipine", "Hypertension", "elder brother", "Blood pressure review", "Peanuts"):
        check(word.encode() not in raw, f"'{word}' does not appear anywhere in the database file")
    check(b"Demo1234" not in raw and DEMO_SECRET.encode() not in raw, "no password or authenticator secret in the database file")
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
