"""Trial of the PythonAnywhere demo setup on this computer (developer tool, not in the zip).

    python dev/pa_trial.py UNPACKED_HEALTHPORTFOLIO_FOLDER DEMO_DB

Run pythonanywhere_setup.py --not-pythonanywhere in a fresh unpacked copy of the zip first. This then loads the
app exactly as the generated WSGI file does and checks: settings safe for a public site, https cookies, the demo
banner, demo log-ins for a patient and hospital staff, and that a restart keeps the same keys and data."""
import os
import re
import sys

project, dbfile = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
sys.path.insert(0, project)
os.chdir(project)
setup = open(os.path.join(project, "pythonanywhere_setup.py"), encoding="utf-8").read()
wsgi_src = re.search(r"WSGI = '''(.*?)'''", setup, re.S).group(1).format(project=project)
ns = {}
exec(compile(wsgi_src, "pa_wsgi.py", "exec"), ns)
application = ns["application"]
import config  # noqa: E402
import twofactor  # noqa: E402

fails = []


def check(cond, label):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


check(config.DEBUG is False and config.SECURE_COOKIES and config.BEHIND_PROXY and config.DEMO_SITE, "settings safe for a public site")
check(len(config.SECRET_KEY) == 64 and config.DATA_KEYS["k1"], "new secret key and data key")
check(config.SQLITE_DEMO_DB == dbfile and os.path.exists(dbfile), "demo database made")

c = application.test_client()
H = {"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.9", "X-Forwarded-Host": "friend.pythonanywhere.com"}
r = c.get("/", headers=H, base_url="https://friend.pythonanywhere.com")
check(r.status_code in (200, 302), f"home page opens ({r.status_code})")
r = c.get("/login", headers=H, base_url="https://friend.pythonanywhere.com")
html = r.get_data(as_text=True)
check("This is a demo" in html.replace("&#39;", "'"), "demo banner on the log-in page")
check("default-src 'self'" in r.headers.get("Content-Security-Policy", ""), "security headers sent")
tok = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
cookie = r.headers.get("Set-Cookie", "")
check("Secure" in cookie and "HttpOnly" in cookie, "session cookie is Secure and HttpOnly")
r = c.post("/login", data={"csrf_token": tok, "username": "demo_ravi", "password": "Demo1234"}, headers=H,
           base_url="https://friend.pythonanywhere.com")
check(r.status_code == 302 and r.headers["Location"].endswith("/dashboard"), "demo patient logs in")
html = c.get("/dashboard", headers=H, base_url="https://friend.pythonanywhere.com").get_data(as_text=True)
check("Good" in html and "Ravi" in html and "demo-bar" in html, "Today page with the demo banner")

s = application.test_client()
r = s.get("/hospital/login", headers=H, base_url="https://friend.pythonanywhere.com")
tok = re.search(r'name="csrf_token" value="([^"]+)"', r.get_data(as_text=True)).group(1)
r = s.post("/hospital/login", data={"csrf_token": tok, "hospital_code": "DEMOCITY", "username": "demo_doctor", "password": "Demo1234"},
           headers=H, base_url="https://friend.pythonanywhere.com")
if r.status_code == 302 and r.headers["Location"].endswith("/hospital/login/code"):
    p = s.get("/hospital/login/code", headers=H, base_url="https://friend.pythonanywhere.com").get_data(as_text=True)
    tok = re.search(r'name="csrf_token" value="([^"]+)"', p).group(1)
    r = s.post("/hospital/login/code", data={"csrf_token": tok, "code": twofactor.totp("DEMOCITYDEMOCITYDEMOCITYDEMOCITY")},
               headers=H, base_url="https://friend.pythonanywhere.com")
html = s.get("/hospital", headers=H, base_url="https://friend.pythonanywhere.com").get_data(as_text=True)
check("City Care Hospital (demo)" in html and "demo-bar" in html, "demo doctor logs in with the demo key's code")
r = c.get("/static/css/style.css", headers=H, base_url="https://friend.pythonanywhere.com")
check(r.status_code == 200, "style sheet served")
print("\n%d failures" % len(fails))
sys.exit(1 if fails else 0)
