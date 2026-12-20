"""Docs after the free online demo on PythonAnywhere and the rename to MediLocker (7 Dec 2026)."""
import io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")


def patch(path, pairs):
    s = io.open(path, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70])
        s = s.replace(a, b)
    io.open(path, "w", encoding="utf-8").write(s)


OLD_48 = s48 = None
guide = os.path.join(HERE, "guide_template.md")
g = io.open(guide, encoding="utf-8").read()
start = g.index("### 4.8 Cheaper option: PythonAnywhere")
end = g.index("\n---\n", start)
NEW_48 = """### 4.8 Free online demo: PythonAnywhere

This is how the public demo at **https://yaswanthreddysanivarapu.pythonanywhere.com** was set up (7 Dec 2026). It is free, but it is a
**demo for fictional data only**: PythonAnywhere's servers are not in India, the demo passwords are public, and every page says so in
a banner. Real patients need the MySQL setup in 4.1–4.7.

PythonAnywhere's free (Beginner) plan has one web app at `USERNAME.pythonanywhere.com`, 512 MB of disk and Python 3.13, but **no MySQL
for accounts made after 15 January 2026**. So the demo runs on SQLite through `sqlite_demo.py`, the same stand-in the scenario tests
use (all 527 pass on it, on Python 3.13 too).

1. Sign up for the free **Beginner** account (pricing page, below the paid plans) and sign in.
2. **Files** tab → *Upload a file* → `Health_Portfolio_App.zip`.
3. **Consoles** tab → *Bash*, then:
   ```bash
   cd ~ && unzip -q Health_Portfolio_App.zip && cd Health_Portfolio_App/HealthPortfolio
   pip3.13 install --user -r requirements.txt
   python3.13 pythonanywhere_setup.py
   ```
   `pythonanywhere_setup.py` writes `config.py` for the demo (debugging off, https cookies, `DEMO_SITE = True`, and a **new** secret
   key and data key made on the server), creates the demo database `~/healthportfolio_data/demo.db` with the demo patients and hospital,
   and writes the web app's WSGI file. It refuses to run anywhere but PythonAnywhere and never overwrites a `config.py` with real
   settings; running it again keeps the keys and the database.
4. **Web** tab → *Add a new web app* → Next → *Manual configuration* → *Python 3.13* → Next. This writes a "Hello World" WSGI file, so
   **run `python3.13 pythonanywhere_setup.py` once more** to put the app's WSGI file back.
5. On the same page: *Static files* → URL `/static/`, directory `/home/USERNAME/Health_Portfolio_App/HealthPortfolio/static`;
   *Force HTTPS* → Enabled; then press the green **Reload** button.
6. **Every month:** sign in, open the Web tab and press **Run until 1 month from today**, or the site is switched off
   (PythonAnywhere emails a week before).

Demo logins: `demo_ravi` / `Demo1234` and `demo_asha` / `Demo1234`; hospital staff at `/hospital/login` with Hospital Code `DEMOCITY`,
`demo_doctor` / `Demo1234`, and the demo authenticator key `DEMOCITYDEMOCITYDEMOCITYDEMOCITY`. To reset the demo, delete
`~/healthportfolio_data/demo.db`, run the setup script again and press Reload. Emails are not sent (no SMTP settings): they go to the
`outbox` folder on the server.
"""
g = g[:start] + NEW_48 + g[end:]
io.open(guide, "w", encoding="utf-8").write(g)

log = os.path.join(ROOT, "PROGRESS_LOG.md")
patch(log, [
    ("| Online | **On hold by your choice (6 Dec): not deploying for now.** Recommended host when ready: DigitalOcean App Platform + managed MySQL in Bangalore (~$20/month); spec ready in `HealthPortfolio/.do/app.yaml`. Needs your GitHub and DigitalOcean accounts (guide 4.7). Emails go to `outbox/` until SMTP_ settings are set |",
     "| Online | **Free demo live (7 Dec): https://yaswanthreddysanivarapu.pythonanywhere.com** (PythonAnywhere free plan, SQLite, fictional data only, demo banner on every page; guide 4.8). **Renew monthly**: Web tab → \"Run until 1 month from today\" (first deadline 7 Jan 2027). For real patients the recommendation is unchanged: DigitalOcean App Platform + managed MySQL in Bangalore (~$20/month, guide 4.7) |"),
    ("| Version | 5.0 with **design 6.0**",
     "| Name | The app is called **MediLocker** everywhere people see it (7 Dec; was \"Health Portfolio\"). Folder and file names are unchanged |\n| Version | 5.0 with **design 6.0**"),
    ("## Log\n",
     "## Log\n\n"
     "### 7 Dec 2026: free online demo, and the app renamed MediLocker (you asked: send it to a friend, give me a link; then: make the app name MediLocker)\n"
     "- **Live demo:** https://yaswanthreddysanivarapu.pythonanywhere.com on PythonAnywhere's free plan (your account; you signed up and uploaded the zip, I did the rest in its console and Web tab). This lifts the 6 Dec \"don't deploy yet\" hold, by your choice of the free website.\n"
     "- **SQLite demo mode:** the free plan has no MySQL since January 2026, so the SQLite stand-in moved from `dev/run_sqlite.py` into `HealthPortfolio/sqlite_demo.py`. New `pythonanywhere_setup.py` writes a demo `config.py` with new keys made on the server, the demo database and the WSGI file (it refuses to run off PythonAnywhere or over real settings; the address is lowercased, as PythonAnywhere does). A `DEMO_SITE` banner on every page (patient and hospital) says it is a demo with public passwords.\n"
     "- **Checked live:** home, login, register, privacy and hospital login answer 200 over https (http redirects), with the CSP, X-Frame-Options DENY and HSTS headers; styles and icons load; the demo banners show; a missing page gives 404. The logins themselves are for you to try (I don't type passwords on a public site). `dev/pa_trial.py` runs the same WSGI path locally on Python 3.13 with demo logins, a staff code, Secure cookies and headers: 0 failures.\n"
     "- **Rename:** `dev/rename_medilocker.py` changed \"Health Portfolio\" to \"MediLocker\" in 26 files (page titles, brand, emails, manifest, authenticator label, Hindi \"मेडीलॉकर\"); the privacy notice now opens \"MediLocker keeps your personal health record and lets hospitals you approve open it.\" Your own `config.py` was not touched (its email sender name still says Health Portfolio). The same rename was made on the server copy, and its 123 files match this folder byte for byte (checksum).\n"
     "- Tests: 121 unit tests and 527 scenario checks pass after the rename; page audit unchanged. Guide 4.8 rewritten for the free demo.\n"),
])
print("docs patched")
