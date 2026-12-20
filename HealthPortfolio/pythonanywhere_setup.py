"""Sets up the free online demo on PythonAnywhere (run it once in a PythonAnywhere Bash console).

    cd ~/Health_Portfolio_App/HealthPortfolio
    pip3.13 install --user -r requirements.txt
    python3.13 pythonanywhere_setup.py

What it does:
  1. writes config.py for a public demo: debugging off, https cookies, DEMO_SITE on, and a NEW random
     secret key and data key made here on the server (nobody else ever sees them);
  2. creates the demo database (SQLite, because the free plan has no MySQL since January 2026)
     with the demo patients and the demo hospital;
  3. writes the web app's WSGI file, if the web app already exists (Web tab -> Add a new web app ->
     Manual configuration -> Python 3.13), and prints the last clicks.

Running it again is safe: it keeps the keys and the database it made the first time.
The demo is for fictional data only: PythonAnywhere's servers are not in India and the demo
passwords are public. Real patients need the MySQL setup in the guide (section 4).
"""
import argparse
import base64
import getpass
import os
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = "# made by pythonanywhere_setup.py"


def write_config(path, domain, dbfile):
    if os.path.exists(path):
        old = open(path, encoding="utf-8").read()
        if MARK in old:
            print(f"config.py already set up for the demo: keeping its keys ({path})")
            return
        if "replace-with-a-long-random-string" not in old:
            # someone's real settings (the zip only ever carries the placeholder): never overwrite them
            sys.exit("config.py here has real settings, so it was left alone. Run this only on a fresh copy "
                     "unpacked from Health_Portfolio_App.zip.")
    secret_key = secrets.token_hex(32)
    data_key = base64.urlsafe_b64encode(os.urandom(32)).decode()
    text = f'''{MARK}
# Settings for the public demo on PythonAnywhere. The two keys below were made on this server.
# Do not share this file. If you delete it, the demo database can no longer be read: delete
# {dbfile} too and run pythonanywhere_setup.py again for a fresh demo.
DB_HOST = "localhost"
DB_PORT = 3306
DB_USER = "unused"
DB_PASSWORD = ""
DB_NAME = "unused"
SQLITE_DEMO_DB = {dbfile!r}

SECRET_KEY = {secret_key!r}
DEBUG = False
SECURE_COOKIES = True
BEHIND_PROXY = True
APP_URL = "https://{domain}"
DEMO_SITE = True

SMTP_HOST = ""          # emails are written to the outbox folder, not sent
SMTP_PORT = 587
SMTP_USER = ""
SMTP_PASSWORD = ""
MAIL_FROM = "MediLocker demo <no-reply@example.org>"

DATA_KEYS = {{"k1": {data_key!r}}}
DATA_KEY_ID = "k1"
GRIEVANCE_NAME = "MediLocker demo"
GRIEVANCE_EMAIL = "grievance@example.org"
'''
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, 0o600)
    print(f"wrote {path} with a new secret key and data key")


def make_database(dbfile):
    sys.path.insert(0, HERE)
    os.chdir(HERE)
    import sqlite_demo
    fresh = sqlite_demo.install(dbfile)
    from app import app  # noqa: F401  (loads config.py and checks the keys)
    if fresh:
        sqlite_demo.seed()
        print(f"made the demo database {dbfile}")
    else:
        print(f"demo database already there: {dbfile}")


WSGI = '''# PythonAnywhere WSGI file for the MediLocker demo (written by pythonanywhere_setup.py)
import os
import sys

PROJECT = {project!r}
sys.path.insert(0, PROJECT)
os.chdir(PROJECT)

import config  # noqa: E402
import sqlite_demo  # noqa: E402

sqlite_demo.install(config.SQLITE_DEMO_DB)

from wsgi import app as application  # noqa: E402,F401
'''


def write_wsgi(domain):
    path = "/var/www/" + domain.replace(".", "_") + "_wsgi.py"
    if not os.path.isdir("/var/www"):
        print("No /var/www folder: not on PythonAnywhere, so no WSGI file written.")
        return None
    with open(path, "w", encoding="utf-8") as f:
        f.write(WSGI.format(project=HERE))
    print(f"wrote {path}")
    return path


def main():
    user = os.environ.get("USER") or getpass.getuser()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # PythonAnywhere writes web addresses (and their WSGI file names) in lowercase
    ap.add_argument("--domain", default=f"{user.lower()}.pythonanywhere.com", type=str.lower,
                    help="the site's address (EU accounts: USER.eu.pythonanywhere.com)")
    ap.add_argument("--db", default=os.path.join(os.path.expanduser("~"), "healthportfolio_data", "demo.db"))
    ap.add_argument("--not-pythonanywhere", action="store_true", help="allow a trial run on another computer")
    args = ap.parse_args()
    if not os.path.isdir("/var/www") and not args.not_pythonanywhere:
        sys.exit("This is for a PythonAnywhere console. (Trial run elsewhere: add --not-pythonanywhere, "
                 "on a fresh copy of the zip only.)")
    os.makedirs(os.path.dirname(args.db), exist_ok=True)

    write_config(os.path.join(HERE, "config.py"), args.domain, args.db)
    make_database(args.db)
    wsgi = write_wsgi(args.domain)

    print("\nLast steps on the Web tab:")
    if not wsgi:
        print("  - (on PythonAnywhere) add a web app first: Manual configuration, Python 3.13; then run this again")
    print(f"  - Static files: URL  /static/   Directory  {os.path.join(HERE, 'static')}")
    print("  - Security: turn on 'Force HTTPS'")
    print(f"  - Press Reload, then open https://{args.domain}")
    print("  - Every month: open the Web tab and press 'Run until 1 month from today' (free plan)")


if __name__ == "__main__":
    main()
