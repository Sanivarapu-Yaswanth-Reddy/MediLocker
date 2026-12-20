"""Page audit (design 6.0 review): opens every page a patient and hospital staff can reach and checks the HTML.

    python dev/page_audit.py

Uses a fresh SQLite copy with the demo users (like e2e.py). For each page it reports:
server errors, unbalanced tags, duplicate ids, images without alt text, form fields without a label,
empty buttons or links, template variables that were never defined, more than one (or no) highlighted
menu item, and links to pages that do not exist."""
import os, re, sys, tempfile
from html.parser import HTMLParser
from urllib.parse import urlparse, urljoin

sp = os.path.dirname(os.path.abspath(__file__))
project = os.path.abspath(os.path.join(sp, "..", "HealthPortfolio"))
dbfile = os.path.join(tempfile.gettempdir(), "health_portfolio_audit.db")
if os.path.exists(dbfile):
    os.remove(dbfile)
sys.argv = ["x", project, dbfile]
exec(open(os.path.join(sp, "run_sqlite.py"), encoding="utf-8").read())
from app import app  # noqa: E402
import jinja2  # noqa: E402
import twofactor  # noqa: E402

app.config["TESTING"] = True
UNDEFINED = set()


class Tracking(jinja2.Undefined):
    """Like the normal Undefined (renders as empty), but remembers names that were printed."""
    def __str__(self):
        UNDEFINED.add(self._undefined_name or "?")
        return ""


app.jinja_env.undefined = Tracking
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
OPTIONAL_END = {"p", "li", "option", "tr", "td", "th", "thead", "tbody", "dt", "dd"}
problems = {}


def problem(url, text):
    problems.setdefault(text, set()).add(url)


class Check(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url, self.stack, self.ids, self.labels_for = url, [], {}, set()
        self.fields, self.open_btn, self.open_a, self.text = [], None, None, ""
        self.label_depth, self.side_active, self.tab_active, self.has_side, self.has_tab = 0, 0, 0, False, False
        self.links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if tag not in VOID:
            self.stack.append(tag)
        if "id" in a:
            if a["id"] in self.ids:
                problem(self.url, f"duplicate id '{a['id']}'")
            self.ids[a["id"]] = 1
        if tag == "img" and "alt" not in a:
            problem(self.url, "image without alt text")
        if tag == "label":
            self.label_depth += 1
            if a.get("for"):
                self.labels_for.add(a["for"])
        if tag in ("input", "select", "textarea") and a.get("type") not in ("hidden", "submit", "button") and "hidden" not in a:
            named = a.get("aria-label") or a.get("aria-labelledby") or a.get("title") or self.label_depth
            self.fields.append((a.get("id"), bool(named), a.get("name")))
        if tag == "button":
            self.open_btn, self.text = a, ""
        if tag == "a":
            self.open_a, self.text = a, ""
            if a.get("href"):
                self.links.append(a["href"])
        if tag in ("svg",) and self.open_btn is not None and "aria-label" in a:
            self.text += "x"
        if "side-link" in cls or "side-user" in cls:
            self.has_side = True
            self.side_active += "active" in cls
        if "tab-link" in cls:
            self.has_tab = True
            self.tab_active += "active" in cls

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag == "label":
            self.label_depth = max(0, self.label_depth - 1)
        if tag == "button" and self.open_btn is not None:
            if not self.text.strip() and not self.open_btn.get("aria-label") and not self.open_btn.get("title"):
                problem(self.url, "button with no text or label")
            self.open_btn = None
        if tag == "a" and self.open_a is not None:
            if not self.text.strip() and not self.open_a.get("aria-label") and not self.open_a.get("title"):
                problem(self.url, f"link with no text: {self.open_a.get('href')}")
            self.open_a = None
        while self.stack and self.stack[-1] != tag and self.stack[-1] in OPTIONAL_END:
            self.stack.pop()
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        else:
            problem(self.url, f"unexpected </{tag}> (open: {'>'.join(self.stack[-4:])})")

    def handle_data(self, data):
        self.text += data

    def close_checks(self):
        left = [t for t in self.stack if t not in OPTIONAL_END and t not in ("html", "body", "head")]
        if left:
            problem(self.url, f"tags never closed: {left[-4:]}")
        for fid, named, name in self.fields:
            if not named and fid not in self.labels_for:
                problem(self.url, f"form field without a label: {name or fid}")
        if self.has_side and self.side_active != 1:
            problem(self.url, f"sidebar highlights {self.side_active} items")
        if self.has_tab and self.tab_active != 1:
            problem(self.url, f"tab bar highlights {self.tab_active} items")


def token(c, url):
    return re.search(r'name="csrf_token" value="([^"]+)"', c.get(url).get_data(as_text=True)).group(1)


SKIP = ("/logout", "/static/", "/export", "/download", "/sw.js", "/manifest", ".csv", ".json", "/lang",
        "/hospital/logout", "/file/", "/card.png", "/qr")


def crawl(c, starts, who, limit=400):
    seen, todo, pages = set(), list(starts), 0
    while todo and pages < limit:
        url = todo.pop(0)
        path = urlparse(url).path
        key = re.sub(r"\d+", "N", url)            # one page per pattern (/history?test_id=N ...)
        if key in seen or any(s in path for s in SKIP):
            continue
        seen.add(key)
        UNDEFINED.clear()
        r = c.get(url)
        pages += 1
        if r.status_code >= 500:
            problem(f"{who} {url}", f"server error {r.status_code}")
            continue
        if r.status_code in (301, 302, 303):
            loc = r.headers["Location"]
            if urlparse(loc).netloc in ("", "localhost"):
                todo.append(urlparse(loc).path + ("?" + urlparse(loc).query if urlparse(loc).query else ""))
            continue
        if r.status_code == 404 and pages > 1:
            problem(f"{who} {url}", "link goes to a missing page (404)")
            continue
        if "text/html" not in r.headers.get("Content-Type", ""):
            continue
        html = r.get_data(as_text=True)
        chk = Check(f"{who} {url}")
        chk.feed(html)
        chk.close_checks()
        for name in UNDEFINED:
            problem(f"{who} {url}", f"template printed an undefined value '{name}'")
        for href in chk.links:
            if href.startswith(("mailto:", "tel:", "#", "javascript:")):
                continue
            u = urlparse(urljoin("http://localhost" + url, href))
            if u.netloc == "localhost":
                todo.append(u.path + ("?" + u.query if u.query else ""))
    return pages


# patient (Ravi has full demo data; Asha is a guardian)
total = 0
for user in ("demo_ravi", "demo_asha"):
    c = app.test_client()
    c.post("/login", data={"csrf_token": token(c, "/login"), "username": user, "password": "Demo1234"})
    total += crawl(c, ["/dashboard", "/more"] + [str(r) for r in app.url_map.iter_rules()
                       if "GET" in r.methods and not r.arguments and not str(r).startswith("/hospital")], user)
    for lang in ("hi",):
        c.post("/lang", data={"csrf_token": token(c, "/dashboard"), "lang": lang, "next": "/dashboard"})
        total += crawl(c, ["/dashboard", "/more", "/record", "/locker", "/health"], user + " [hi]", limit=20)

# guest pages
g = app.test_client()
total += crawl(g, ["/", "/login", "/register", "/forgot-password", "/privacy", "/leaflet", "/hospital/login"], "guest", limit=40)

# hospital staff
for staff in ("demo_admin", "demo_doctor", "demo_desk"):
    s = app.test_client()
    r = s.post("/hospital/login", data={"csrf_token": token(s, "/hospital/login"), "hospital_code": "DEMOCITY",
                                        "username": staff, "password": "Demo1234"})
    if r.status_code == 302 and r.headers["Location"].endswith("/hospital/login/code"):
        s.post("/hospital/login/code", data={"csrf_token": token(s, "/hospital/login/code"),
                                             "code": twofactor.totp("DEMOCITYDEMOCITYDEMOCITYDEMOCITY")})
    total += crawl(s, ["/hospital/"] + [str(r) for r in app.url_map.iter_rules()
                       if "GET" in r.methods and not r.arguments and str(r).startswith("/hospital")], staff)

print(f"{total} pages opened\n")
for text, urls in sorted(problems.items(), key=lambda kv: -len(kv[1])):
    print(f"[{len(urls):3}] {text}")
    for u in sorted(urls)[:40]:
        print("        ", u)
print(f"\n{len(problems)} kinds of problem")
