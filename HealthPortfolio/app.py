"""MediLocker: Flask app.

Routes and SQL live here. Calculations (status, ranges, validation, charts)
live in logic.py, and the database connection lives in db.py.
"""
import hashlib
import hmac
import json
import math
import secrets
import smtplib
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from urllib.parse import parse_qsl, urlencode, urlsplit

import mysql.connector
import segno
from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, send_from_directory, session, url_for)
from itsdangerous import BadSignature, URLSafeSerializer, URLSafeTimedSerializer
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import config
import db
import mailer
import fhir_export
import i18n
import privacy as P
import standards as STD
import twofactor
from locker_logic import EMERGENCY_HOURS, new_locker_id, new_otp
import reminders
import report_reader
from db import commit, execute, insert, query, query_one
from fieldcrypt import blind, enc
from logic import (ACTIVITY_LEVELS, ALLERGY_SEVERITIES, BLOOD_GROUPS, CHECKS, CORE_METRICS,
                   GENDERS, LIFESTYLE_METRICS, MAX_VALUE, MED_KINDS, RISK_AGES, SMOKING_STATUSES,
                   add_changes, alert_message, band_for, bmi, body_metrics, build_chart,
                   calc_age, check_dob, check_password, check_username, checkup_plan,
                   classify, clean_text, condition_flags, egfr_ckd_epi_2021, fmt_num,
                   hard_limit_error, heart_risk, is_bp_medicine, lifestyle_metrics_for,
                   lifestyle_pct, lifestyle_state, parse_date, parse_decimal, parse_lifestyle,
                   pick_range, range_text, risk_level, severity, to_dec, unit_warning,
                   HARD_LIMITS, SOFT_MIN, UNIT_TIPS)

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,       # JavaScript can not read the session cookie
    SESSION_COOKIE_SAMESITE="Lax",      # other sites can not send it with their forms
    SESSION_COOKIE_SECURE=config.SECURE_COOKIES,
    MAX_CONTENT_LENGTH=256 * 1024,      # no form needs more than this
)
db.init_app(app)

if not config.DEBUG and config.SECRET_KEY.startswith("replace-"):
    raise RuntimeError("Put a real SECRET_KEY in config.py before running with DEBUG off.")

MAX_FAILED_LOGINS = 5
IMPORT_MAX_BYTES = 6 * 1024 * 1024    # a lab report PDF; every other form stays under 256 KB
PHONE_IMPORT_MAX_BYTES = 40 * 1024 * 1024   # an Apple Health export zip (version 5.0)
UPLOAD_LIMITS = {"import_report": IMPORT_MAX_BYTES, "docs.documents": IMPORT_MAX_BYTES + 64 * 1024,
                 "phone.phone_import": PHONE_IMPORT_MAX_BYTES}
LOCK_MINUTES = 15
PER_PAGE = 25
IDLE_MINUTES = 60
STATUSES = ("LOW", "NORMAL", "HIGH", "NO RANGE")
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no 0/O or 1/I/L to mix up
DUMMY_HASH = generate_password_hash("timing-equaliser-not-a-password")
_KEEP = object()

# ====================================================================== template helpers


@app.template_filter("num")
def num_filter(x, places=None):
    return fmt_num(x, places)


@app.template_filter("nice_date")
def nice_date(d):
    if not d:
        return "—"
    return f"{d.day} {d:%b %Y}"


@app.template_filter("nice_datetime")
def nice_datetime(dt):
    if not dt:
        return "—"
    return f"{dt.day} {dt:%b %Y, %H:%M}"


@app.template_filter("ago")
def ago(d):
    if not d:
        return ""
    days = (date.today() - d).days
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 31:
        return f"{days} days ago"
    months = max(1, days // 30)
    if months < 12:
        return f"{months} month{'s' if months > 1 else ''} ago"
    years = max(1, days // 365)
    return f"{years} year{'s' if years > 1 else ''} ago"


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def page_url(page):
    args = request.args.to_dict()
    args["page"] = page
    return url_for(request.endpoint, **(request.view_args or {}), **args)


def plain_num(x):
    """A number for a form box: like fmt_num, without thousands commas."""
    return fmt_num(x).replace(",", "")


def flash_done(n, ok, missing):
    """The message after changing n rows: ok when something changed, else missing (shown as an error)."""
    flash(ok if n else missing, "success" if n else "error")


def send_mail(to, subject, body, what):
    """Send one email. Returns mailer's status ("sent" or "saved"), or None after logging a failure."""
    try:
        return mailer.send(to, subject, body)[0]
    except (OSError, smtplib.SMTPException):
        app.logger.exception("Could not send %s", what)
        return None


def latest_adult_dob():
    """The latest date of birth that is 18 today (29 February becomes 28 February)."""
    t = date.today()
    try:
        return t.replace(year=t.year - 18)
    except ValueError:
        return t.replace(year=t.year - 18, day=28)


@app.template_global("icon")
def icon(name, cls=""):
    """One of the line icons in static/icons.svg (design 6.0), decorative: screen readers skip it."""
    from markupsafe import Markup, escape
    href = url_for("static", filename="icons.svg") + "#" + escape(name)
    return Markup(f'<svg class="icon {escape(cls)}" aria-hidden="true" focusable="false"><use href="{href}"></use></svg>')


@app.template_global("_")
def translate_text(text):
    return i18n.translate(text, g.get("lang", "en"))


@app.context_processor
def template_globals():
    return {
        "max_dob": latest_adult_dob(),
        "csrf_token": csrf_token,
        "range_text": range_text,
        "page_url": page_url,
        "metrics": user_metrics(g.user) if g.get("user") else LIFESTYLE_METRICS,
        "today": date.today(),
        "open_alert_count": g.get("open_alerts", 0),
        # a public demo (e.g. the free online copy): every page says not to enter real health information
        "demo_site": getattr(config, "DEMO_SITE", False),
    }

# ====================================================================== security


@app.before_request
def pick_language():
    """Version 5.0: English or Hindi, from the "lang" cookie set by the switch in the footer."""
    g.lang = request.cookies.get("lang") if request.cookies.get("lang") in i18n.LANGS else "en"


@app.route("/lang", methods=["POST"])
def set_language():
    lang = request.form.get("lang")
    resp = redirect(safe_next(request.form.get("next")) or url_for("home"))
    if lang in i18n.LANGS:
        resp.set_cookie("lang", lang, max_age=365 * 86400, samesite="Lax", secure=config.SECURE_COOKIES)
    return resp


@app.before_request
def check_csrf():
    """Every POST form must send back the secret token from this user's session."""
    if request.method == "POST":
        if request.endpoint in UPLOAD_LIMITS:              # only these pages take file uploads
            request.max_content_length = UPLOAD_LIMITS[request.endpoint]
        sent = request.form.get("csrf_token", "").encode()
        expected = session.get("csrf", "").encode()
        if not sent or not expected or not secrets.compare_digest(sent, expected):
            abort(400, "This form has expired or came from another site. Go back, refresh the page and try again.")


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "frame-ancestors 'none'; form-action 'self'; base-uri 'self'")
    if config.SECURE_COOKIES:
        # served over https: tell browsers to always use https for this site
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.endpoint != "static":
        # health pages must not be kept in the browser cache: after logging out,
        # the Back button must not show someone's results
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.errorhandler(mysql.connector.Error)
def database_error(e):
    app.logger.exception("Database error")
    return render_template(
        "error.html", code=503, title="Database problem",
        message="The app could not reach the database. Check that MySQL is running and that "
                "the details in config.py are right, then try again.",
        detail=str(e) if config.DEBUG else None), 503


@app.errorhandler(HTTPException)
def http_error(e):
    titles = {400: "Something went wrong with that form", 403: "Not allowed",
              404: "Page not found", 405: "Not allowed", 413: "Too much data"}
    messages = {404: "That page does not exist, or the item was deleted.",
                413: "That file is too big. Lab report PDFs are usually well under 6 MB; try downloading it again from your lab.",
                405: "That address can not be opened directly. Use the buttons in the app."}
    return render_template(
        "error.html", code=e.code, title=titles.get(e.code, e.name),
        message=messages.get(e.code, e.description)), e.code


if not config.DEBUG:  # while developing, Flask's own error page with the traceback is more useful
    @app.errorhandler(Exception)
    def unexpected_error(e):
        app.logger.exception("Unexpected error")
        return render_template("error.html", code=500, title="Something went wrong",
                               message="An unexpected error happened. Please try again."), 500


def auth_marker(password_hash):
    """Part of the password hash kept in the session. When the password changes,
    every other logged-in browser stops matching and is logged out."""
    return password_hash[-16:]


def safe_next(target):
    """Only allow redirects to pages on this site (stops 'open redirect' tricks)."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    parts = urlsplit(target)
    if parts.scheme or parts.netloc:
        return None
    return target


def this_page():
    """Where to come back to after logging in. Only for GET: a form can't be sent again."""
    return request.full_path.rstrip("?") if request.method == "GET" else None


USER_COLUMNS = """user_id, username, name, date_of_birth, gender, height_cm, weight_kg, activity_level, smoking_status,
                  blood_group, password_hash, recovery_hash, created_at, email, email_verified, reminders_enabled,
                  email_link_sent_at, locker_id, abha_number, abha_address, locker_enabled, notice_version,
                  nominee_link_id, managed_by"""


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        uid = session.get("user_id")
        if uid is None:
            return redirect(url_for("login", next=this_page()))
        now = datetime.now().timestamp()
        if now - session.get("seen", now) > IDLE_MINUTES * 60:
            # health data on a shared computer: log out after a long time without activity
            end_server_session()
            session.clear()
            flash(f"You were logged out after {IDLE_MINUTES} minutes without activity. Please log in again.", "info")
            return redirect(url_for("login", next=this_page()))
        session["seen"] = now
        user = query_one(f"SELECT {USER_COLUMNS}, totp_secret IS NOT NULL AS two_step FROM users WHERE user_id = %s", (uid,))
        if (user is None or session.get("auth") != auth_marker(user["password_hash"])
                or not server_session_ok("user", uid)):
            session.clear()
            flash("Please log in again.", "info")
            return redirect(url_for("login"))
        user["gender"] = (user["gender"] or "").upper()
        g.user = g.owner = user
        # version 4.1: a changed privacy notice is shown once before anything else (DPDP Act)
        if P.needs_notice(user["notice_version"]) and request.endpoint not in NOTICE_EXEMPT:
            return redirect(url_for("notice_update", next=this_page()))
        # version 5.0: a parent looking after a child's profile sees the child's record on every page,
        # except the pages about their own account
        acting = session.get("acting_for")
        if acting and request.endpoint not in OWNER_ENDPOINTS:
            child = query_one(f"SELECT {USER_COLUMNS}, FALSE AS two_step FROM users WHERE user_id = %s AND managed_by = %s",
                              (acting, uid))
            if child is None or calc_age(child["date_of_birth"], date.today()) >= ADULT_AGE:
                session.pop("acting_for", None)
                flash(f"{child['name']} is now {ADULT_AGE}: hand their profile over to them on the Family page." if child
                      else "That profile is no longer yours to look after.", "info")
                return redirect(url_for("fam.family"))
            child["gender"] = (child["gender"] or "").upper()
            g.user = child
        g.open_alerts = query_one(
            "SELECT COUNT(*) AS n FROM health_alerts WHERE user_id = %s AND is_resolved = FALSE",
            (g.user["user_id"],))["n"]
        return view(*args, **kwargs)
    return wrapped


ADULT_AGE = 18
# pages that are always about the signed-in person's own account, even while looking after a child
OWNER_ENDPOINTS = {"profile", "two_step", "notice_update", "logout", "privacy_notice", "fam.family", "fam.switch",
                   "fam.add_child", "fam.handover", "fam.delete_child"}

NOTICE_EXEMPT = {"notice_update", "logout", "privacy_notice", "profile", "export_everything", "ml.export_fhir"}


def record_consent(user_id, purpose, action, given_by=None):
    """Append to consent_records (never edited): what was agreed or withdrawn, when, under which notice.
    given_by: the parent who consented for a child (version 5.0). No commit."""
    execute("""INSERT INTO consent_records (user_id, purpose, action, notice_version, given_by_user_id, at)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, purpose, action, P.NOTICE_VERSION, given_by, datetime.now().replace(microsecond=0)))


def erase_account(uid):
    """Delete a person and everything of theirs (account delete, or a parent deleting a child's profile). No commit.
    The access log is kept for a year without the person's identity (DPDP Rules), then purge_old_logs.py deletes it."""
    t = datetime.now().replace(microsecond=0)
    for a in query("SELECT staff_id, hospital_id, section, at FROM access_log WHERE patient_id = %s", (uid,)):
        execute("""INSERT INTO access_log_archive (subject_hash, staff_id, hospital_id, section, at, archived_at)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (P.subject_hash(uid, app.secret_key), a["staff_id"], a["hospital_id"], a["section"], a["at"], t))
    execute("""UPDATE users SET nominee_link_id = NULL WHERE nominee_link_id IN
               (SELECT link_id FROM guardian_links WHERE patient_id = %s OR guardian_user_id = %s)""", (uid, uid))
    execute("UPDATE grievances SET user_id = NULL WHERE user_id = %s", (uid,))
    execute("UPDATE consent_records SET given_by_user_id = NULL WHERE given_by_user_id = %s", (uid,))
    for table in ("consent_records", "user_devices", "dose_log", "documents", "share_links"):
        execute(f"DELETE FROM {table} WHERE user_id = %s", (uid,))
    execute("DELETE FROM user_sessions WHERE kind = 'user' AND owner_id = %s", (uid,))
    # MediLocker: the person's requests, access log and hospital records, and guardian links both ways
    execute("UPDATE access_requests SET decided_by_user_id = NULL WHERE decided_by_user_id = %s", (uid,))
    for table in ("access_log", "visit_records", "reported_history", "access_requests"):
        execute(f"DELETE FROM {table} WHERE patient_id = %s", (uid,))
    execute("DELETE FROM guardian_links WHERE patient_id = %s OR guardian_user_id = %s", (uid, uid))
    for table in ("health_alerts", "health_records", "lifestyle_records", "conditions",
                  "allergies", "medications", "checkups_done", "users"):
        execute(f"DELETE FROM {table} WHERE user_id = %s", (uid,))


def assign_locker_id(user_id):
    """Give a user their MediLocker number (12 digits with a check digit) if they have none. No commit."""
    for _ in range(50):
        lid = new_locker_id()
        if not query_one("SELECT 1 AS x FROM users WHERE locker_id = %s", (lid,)):
            execute("UPDATE users SET locker_id = %s WHERE user_id = %s AND locker_id IS NULL", (lid, user_id))
            return query_one("SELECT locker_id FROM users WHERE user_id = %s", (user_id,))["locker_id"]
    raise RuntimeError("Could not find a free MediLocker number")


def new_recovery_code():
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(16))
    return "-".join(raw[i:i + 4] for i in range(0, 16, 4))


def normalise_code(text):
    return "".join(ch for ch in (text or "").upper() if ch.isalnum())


def locked_message(user):
    if user and user["locked_until"] and user["locked_until"] > datetime.now():
        mins = math.ceil((user["locked_until"] - datetime.now()).total_seconds() / 60)
        return f"Too many failed attempts. Please wait {mins} minute{'s' if mins != 1 else ''} and try again."
    return None


def record_failed_attempt(user):
    fails = (user["failed_logins"] or 0) + 1
    locked_until = None
    if fails >= MAX_FAILED_LOGINS:
        locked_until = datetime.now() + timedelta(minutes=LOCK_MINUTES)
        fails = 0
    execute("UPDATE users SET failed_logins = %s, locked_until = %s WHERE user_id = %s",
            (fails, locked_until, user["user_id"]))
    commit()


def new_server_session(kind, owner_id):
    """Version 4.1: every signed-in browser also has a row in user_sessions. Logging out deletes it,
    so a copy of the session cookie taken earlier stops working. Returns the id for the cookie."""
    sid = secrets.token_urlsafe(32)
    execute("INSERT INTO user_sessions (sid_hash, kind, owner_id, created_at) VALUES (%s, %s, %s, %s)",
            (hashlib.sha256(sid.encode()).hexdigest(), kind, owner_id, datetime.now().replace(microsecond=0)))
    commit()
    return sid


def server_session_ok(kind, owner_id):
    sid = session.get("sid")
    return bool(sid) and bool(query_one("SELECT 1 AS x FROM user_sessions WHERE sid_hash = %s AND kind = %s AND owner_id = %s",
                                        (hashlib.sha256(sid.encode()).hexdigest(), kind, owner_id)))


def end_server_session():
    sid = session.get("sid")
    if sid:
        execute("DELETE FROM user_sessions WHERE sid_hash = %s", (hashlib.sha256(sid.encode()).hexdigest(),))
        commit()


def start_session(user_id, name, password_hash):
    end_server_session()   # a browser signed in as someone else (or as staff) is signed out first
    session.clear()  # a fresh session on login stops "session fixation"
    session["user_id"] = user_id
    session["name"] = name
    session["auth"] = auth_marker(password_hash)
    session["seen"] = datetime.now().timestamp()
    session["sid"] = new_server_session("user", user_id)


def show_recovery_code(code, username):
    """Show a new recovery code once, on its own page."""
    session["new_recovery_code"] = code
    session["new_recovery_user"] = username
    return redirect(url_for("recovery_code_page"))


def unlock(user_id):
    """A right password or code: the count of failed attempts starts again. No commit."""
    execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE user_id = %s", (user_id,))


def ticket_alive(t):
    """True while a half-finished sign-in or reset (a dict with "until") has time left."""
    try:
        return datetime.fromisoformat(t["until"]) > datetime.now()
    except (KeyError, TypeError, ValueError):
        return False

# ====================================================================== limits per address (version 4.1)
# The per-account lockout stops guessing one password; these limits stop one address from trying
# many accounts, creating many accounts, or flooding the grievance form. The address itself is not
# stored, only a keyed hash, and purge_old_logs.py deletes the records after two days.

RATE_LIMITS = {               # bucket: (most events, in so many minutes)
    "login": (20, 10),        # failed patient logins
    "code": (20, 10),         # wrong sign-in codes
    "forgot": (10, 30),       # wrong recovery codes
    "register": (5, 60),      # accounts created
    "grievance": (5, 60),     # grievances filed
    "staff_login": (20, 10),  # failed staff logins
}


def ip_hash():
    return hmac.new(app.secret_key.encode(), f"ip:{request.remote_addr}".encode(), hashlib.sha256).hexdigest()


def rate_limited(bucket):
    """A message when this address used up its limit for the bucket, else None."""
    most, minutes = RATE_LIMITS[bucket]
    n = query_one("SELECT COUNT(*) AS n FROM rate_events WHERE bucket = %s AND ip_hash = %s AND at > %s",
                  (bucket, ip_hash(), datetime.now() - timedelta(minutes=minutes)))["n"]
    if n >= most:
        return f"Too many attempts from your network. Please wait {minutes} minutes and try again."
    return None


def note_rate(bucket):
    execute("INSERT INTO rate_events (bucket, ip_hash, at) VALUES (%s, %s, %s)",
            (bucket, ip_hash(), datetime.now().replace(microsecond=0)))
    commit()

# ====================================================================== two-step sign-in (version 4.1)
# Shared by patients (users table) and hospital staff (staff table). After the password, the
# browser only holds a short "ticket"; the session proper starts once the second step is done.

TWO_STEP_TABLES = {"user": ("users", "user_id"), "staff": ("staff", "staff_id")}
TICKET_MINUTES = 5
LOGIN_CODE_MINUTES = 10


def qr_svg(text, scale=4):
    """A QR code as inline SVG (allowed by the page's security policy, unlike scripts)."""
    return segno.make(text, error="m").svg_inline(scale=scale, dark="#0b1f33", border=2)


def second_step_row(kind, row_id):
    table, col = TWO_STEP_TABLES[kind]
    extra = ", email, email_verified, login_code_hash, login_code_expires" if kind == "user" else ", hospital_id"
    return query_one(f"""SELECT {col}, {col} AS id, username, name, password_hash, failed_logins, locked_until,
                                totp_secret, totp_pending, totp_last_step, backup_hashes{extra}
                         FROM {table} WHERE {col} = %s""", (row_id,))


def login_code_hash(user_id, code):
    return hmac.new(app.secret_key.encode(), f"login:{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


def check_second_step(kind, row, text):
    """'app', 'email' or 'backup' when the code is right (and uses it up), else None. No commit."""
    table, col = TWO_STEP_TABLES[kind]
    digits = twofactor.clean_code(text)
    if row["totp_secret"] and len(digits) == twofactor.DIGITS:
        step = twofactor.verify(row["totp_secret"], digits, row["totp_last_step"])
        if step is not None:
            execute(f"UPDATE {table} SET totp_last_step = %s WHERE {col} = %s", (step, row["id"]))
            return "app"
    if (kind == "user" and len(digits) == 6 and row.get("login_code_hash") and row.get("login_code_expires")
            and row["login_code_expires"] > datetime.now()
            and hmac.compare_digest(row["login_code_hash"], login_code_hash(row["id"], digits))):
        execute("UPDATE users SET login_code_hash = NULL, login_code_expires = NULL WHERE user_id = %s", (row["id"],))
        return "email"
    ok, rest = twofactor.use_backup(text, row["backup_hashes"], app.secret_key)
    if ok:
        execute(f"UPDATE {table} SET backup_hashes = %s WHERE {col} = %s", (rest or None, row["id"]))
        return "backup"
    return None


def start_ticket(key, row_id, password_hash, next_url=None):
    end_server_session()
    session.clear()
    session[key] = {"id": row_id, "mark": auth_marker(password_hash), "next": next_url,
                    "until": (datetime.now() + timedelta(minutes=TICKET_MINUTES)).isoformat()}


def read_ticket(key, kind):
    """(row, ticket) while the half-finished sign-in is valid, else (None, None)."""
    t = session.get(key)
    row = second_step_row(kind, t.get("id")) if ticket_alive(t) else None
    if not row or not row["totp_secret"] or auth_marker(row["password_hash"]) != t.get("mark"):
        session.pop(key, None)
        return None, None
    return row, t


def mask_email(email):
    name, _, domain = (email or "").partition("@")
    return (name[:2] + "***@" + domain) if domain else ""


def two_step_action(kind, row, f, can_turn_off=True):
    """The forms on the two-step page. Returns (error, message, new backup codes or None). No commit."""
    table, col = TWO_STEP_TABLES[kind]
    action = f.get("action")
    if action == "start":
        if row["totp_secret"]:
            return "Two-step sign-in is already on.", None, None
        execute(f"UPDATE {table} SET totp_pending = %s WHERE {col} = %s", (enc(twofactor.new_secret()), row["id"]))
        return None, None, None
    if action == "cancel":
        execute(f"UPDATE {table} SET totp_pending = NULL WHERE {col} = %s", (row["id"],))
        return None, None, None
    if action == "confirm":
        pending = row["totp_pending"]
        step = twofactor.verify(pending, f.get("code")) if pending else None
        if step is None:
            return ("That code is not right. Type the newest 6-digit code from the app, and check that "
                    "the time on your phone is set automatically."), None, None
        codes = twofactor.new_backup_codes()
        execute(f"""UPDATE {table} SET totp_secret = %s, totp_pending = NULL, totp_last_step = %s, backup_hashes = %s
                    WHERE {col} = %s""", (enc(pending), step, twofactor.hash_backup_codes(codes, app.secret_key), row["id"]))
        return None, "Two-step sign-in is on. Save your backup codes now: they are shown only once.", codes
    if action == "new_codes":
        if not row["totp_secret"] or not check_second_step(kind, row, f.get("code")):
            return "That code is not right.", None, None
        codes = twofactor.new_backup_codes()
        execute(f"UPDATE {table} SET backup_hashes = %s WHERE {col} = %s",
                (twofactor.hash_backup_codes(codes, app.secret_key), row["id"]))
        return None, "New backup codes made. The old ones no longer work.", codes
    if action == "off" and can_turn_off:
        if not check_password_hash(row["password_hash"], f.get("current_password", "")):
            return "Your password is not correct.", None, None
        if not row["totp_secret"] or not check_second_step(kind, row, f.get("code")):
            return "That code is not right.", None, None
        execute(f"""UPDATE {table} SET totp_secret = NULL, totp_pending = NULL, totp_last_step = NULL, backup_hashes = NULL
                    WHERE {col} = %s""", (row["id"],))
        return None, "Two-step sign-in is off. Only your password protects your account now.", None
    abort(400)


def two_step_page_data(row, account):
    pending = row["totp_pending"]
    return {"on": bool(row["totp_secret"]), "pending": bool(pending),
            "qr": qr_svg(twofactor.otpauth_uri(pending, account), scale=5) if pending else None,
            "secret": twofactor.format_secret(pending) if pending else None,
            "left": twofactor.backup_left(row["backup_hashes"])}

# ====================================================================== shared data helpers


def all_tests():
    if "tests" not in g:
        g.tests = query(
            """SELECT t.test_id, t.test_name, t.unit, c.category_id, c.category_name
               FROM test_types t
               JOIN test_categories c ON c.category_id = t.category_id
               ORDER BY c.category_id, t.test_id""")
    return g.tests


def tests_by_id():
    return {t["test_id"]: t for t in all_tests()}


def ranges_for(test_id):
    """All reference ranges are loaded once per request instead of one query per result."""
    if "ranges" not in g:
        g.ranges = {}
        for r in query("""SELECT test_id, minimum_value, maximum_value, applicable_gender,
                                 age_min, age_max
                          FROM reference_ranges ORDER BY range_id"""):
            r["applicable_gender"] = (r["applicable_gender"] or "").upper()
            g.ranges.setdefault(r["test_id"], []).append(r)
    return g.ranges.get(test_id, [])


def evaluate(row, user, on_date=None):
    """Adds status, low, high, combined and status_cls to a health_records row."""
    when = on_date or row["test_date"]
    age = calc_age(user["date_of_birth"], when)
    rng = pick_range(ranges_for(row["test_id"]), user["gender"], age)
    row["status"], row["low"], row["high"], row["combined"] = classify(row["val"], rng)
    row["status_cls"] = row["status"].replace(" ", "")
    band = band_for(row["test_id"], row["val"], row["status"])
    row["band_label"], row["band_level"] = band if band else (None, None)
    return row


def alert_fields(test, r):
    """(alert_type, severity, message) for an evaluated LOW or HIGH result."""
    return (r["status"] + "_VALUE",
            severity(r["status"], r["val"], r["low"], r["high"], r["band_level"]),
            alert_message(test["test_name"], test["unit"], r["status"], r["val"], r["low"], r["high"], r["band_label"]))


def user_records(user):
    rows = query(
        """SELECT hr.record_id, hr.test_id, t.test_name, t.unit, c.category_id, c.category_name,
                  hr.`value` AS val, hr.test_date, hr.remarks
           FROM health_records hr
           JOIN test_types t ON t.test_id = hr.test_id
           JOIN test_categories c ON c.category_id = t.category_id
           WHERE hr.user_id = %s
           ORDER BY hr.test_date DESC, hr.record_id DESC""", (user["user_id"],))
    for r in rows:
        evaluate(r, user)
    return rows


def latest_per_test(rows):
    """rows newest first: keep the first (newest) row of each test."""
    latest = {}
    for r in rows:
        latest.setdefault(r["test_id"], r)
    return list(latest.values())


def latest_record_id(user_id, test_id):
    r = query_one(
        """SELECT record_id FROM health_records WHERE user_id = %s AND test_id = %s
           ORDER BY test_date DESC, record_id DESC LIMIT 1""", (user_id, test_id))
    return r["record_id"] if r else None


def refresh_test_alerts(user, test, before_latest_id=_KEEP, changed_record_id=None, value_changed=False):
    """Make the alerts for one test match its results.

    Rules:
      * only the newest result of a test can have an open alert;
      * if the newest result is LOW/HIGH it has an alert (created if missing);
      * if the newest result changed, or a different result became the newest
        (for example the newest one was deleted), its alert is opened again;
      * a result that is now NORMAL has its alert closed;
      * an older result that was edited keeps a true message, or loses its
        alert if it is no longer LOW/HIGH.
    Returns (number of alerts closed, "created" / "updated" / "reopened" / None).
    """
    uid, tid = user["user_id"], test["test_id"]
    latest = query_one(
        """SELECT record_id, test_id, `value` AS val, test_date FROM health_records
           WHERE user_id = %s AND test_id = %s
           ORDER BY test_date DESC, record_id DESC LIMIT 1""", (uid, tid))
    latest_id = latest["record_id"] if latest else 0

    closed = execute(
        """UPDATE health_alerts SET is_resolved = TRUE
           WHERE user_id = %s AND test_id = %s AND is_resolved = FALSE
             AND (record_id IS NULL OR record_id <> %s)""", (uid, tid, latest_id))

    if changed_record_id and changed_record_id != latest_id:
        own = query_one("SELECT alert_id FROM health_alerts WHERE user_id = %s AND record_id = %s",
                        (uid, changed_record_id))
        rec = query_one("""SELECT record_id, test_id, `value` AS val, test_date FROM health_records
                           WHERE record_id = %s""", (changed_record_id,))
        if own and rec:
            evaluate(rec, user)
            if rec["status"] in ("LOW", "HIGH"):
                execute("UPDATE health_alerts SET alert_type = %s, severity = %s, message = %s WHERE alert_id = %s",
                        alert_fields(test, rec) + (own["alert_id"],))
            else:
                execute("DELETE FROM health_alerts WHERE alert_id = %s", (own["alert_id"],))

    if latest is None:
        return closed, None

    evaluate(latest, user)
    own = query_one("SELECT alert_id, is_resolved FROM health_alerts WHERE user_id = %s AND record_id = %s LIMIT 1",
                    (uid, latest_id))
    became_latest = before_latest_id is not _KEEP and before_latest_id != latest_id
    reopen = became_latest or (changed_record_id == latest_id and value_changed)

    if latest["status"] in ("LOW", "HIGH"):
        a_type, sev, msg = alert_fields(test, latest)
        if own is None:
            insert("""INSERT INTO health_alerts (user_id, test_id, record_id, alert_type, severity, message)
                      VALUES (%s, %s, %s, %s, %s, %s)""", (uid, tid, latest_id, a_type, sev, msg))
            return closed, "created"
        if reopen:
            execute("""UPDATE health_alerts
                       SET alert_type = %s, severity = %s, message = %s,
                           created_at = CURRENT_TIMESTAMP, is_resolved = FALSE
                       WHERE alert_id = %s""", (a_type, sev, msg, own["alert_id"]))
            return closed, ("reopened" if own["is_resolved"] else "updated")
        execute("UPDATE health_alerts SET alert_type = %s, severity = %s, message = %s WHERE alert_id = %s",
                (a_type, sev, msg, own["alert_id"]))
        return closed, None

    if own and not own["is_resolved"]:
        closed += execute("UPDATE health_alerts SET is_resolved = TRUE WHERE alert_id = %s", (own["alert_id"],))
    return closed, None


def refresh_all_alerts(user):
    """After gender or date of birth changes, statuses can change for every test."""
    tests = tests_by_id()
    for r in query("SELECT DISTINCT test_id FROM health_records WHERE user_id = %s", (user["user_id"],)):
        refresh_test_alerts(user, tests[r["test_id"]])


def paginate(items, page):
    pages = max(1, math.ceil(len(items) / PER_PAGE))
    page = min(max(page or 1, 1), pages)
    start = (page - 1) * PER_PAGE
    return items[start:start + PER_PAGE], {"page": page, "pages": pages, "total": len(items)}


def user_metrics(user):
    """The lifestyle measures with this user's own weight, waist and alcohol targets."""
    return lifestyle_metrics_for(user["height_cm"], user["gender"])


LIFESTYLE_COLUMNS = ", ".join(LIFESTYLE_METRICS)   # fixed column names, never from the user


def lifestyle_summary(user, days):
    """Averages over the last `days` days (per day logged). The four core measures are
    always listed; weight, waist, cigarettes and alcohol only when something was logged."""
    start = date.today() - timedelta(days=days - 1)
    rows = query(f"""SELECT {LIFESTYLE_COLUMNS}
                     FROM lifestyle_records WHERE user_id = %s AND record_date >= %s""",
                 (user["user_id"], start))
    if not rows:
        return None
    out = {"days": len(rows), "period": days, "items": []}
    for key, m in user_metrics(user).items():
        vals = [to_dec(r[key]) for r in rows if r[key] is not None]
        if not vals and key not in CORE_METRICS:
            continue
        avg = (sum(vals) / len(vals)) if vals else None
        out["items"].append({"key": key, "m": m, "avg": avg, "count": len(vals),
                             "state": lifestyle_state(m, avg), "pct": lifestyle_pct(m, avg)})
    return out


def test_info_for_js(user):
    """Unit, range and sanity limits per test, for the live hints on the form."""
    age = calc_age(user["date_of_birth"], date.today())
    info = {}
    for t in all_tests():
        rng = pick_range(ranges_for(t["test_id"]), user["gender"], age)
        low, high, combined = rng if rng else (None, None, False)
        hard = HARD_LIMITS.get(t["test_id"])
        info[t["test_id"]] = {
            "unit": t["unit"],
            "low": None if low is None else float(low),
            "high": None if high is None else float(high),
            "range": range_text(low, high) if rng else None,
            "combined": combined,
            "hard": [float(hard[0]), float(hard[1]), hard[2]] if hard else None,
            "softMin": float(SOFT_MIN[t["test_id"]]) if t["test_id"] in SOFT_MIN else None,
            "tip": UNIT_TIPS.get(t["test_id"]),
            "alt": report_reader.alt_units(t["test_id"]),
        }
    return info

DOSE_SLOTS = {"morning": "Morning", "afternoon": "Afternoon", "evening": "Evening", "night": "Night"}   # version 5.0


def by_text(rows, *keys):
    """Sort rows by text columns in Python: the database can't sort encrypted text (version 4.1).
    A key may be a column name or a function of the row."""
    def sort_key(r):
        return tuple(k(r) if callable(k) else str(r.get(k) or "").casefold() for k in keys)
    return sorted(rows, key=sort_key)


SEVERITY_ORDER = {"SEVERE": 0, "MODERATE": 1, "MILD": 2}


def allergies_of(user_id, columns="allergy_id, substance, reaction, severity", worst_first=False):
    rows = query(f"SELECT {columns} FROM allergies WHERE user_id = %s", (user_id,))
    if worst_first:
        return by_text(rows, lambda r: SEVERITY_ORDER.get(r["severity"], 3), "substance")
    return by_text(rows, "substance")


def active_conditions(user_id, include_private=True):
    """include_private=False hides conditions the person marked private (for hospitals, version 5.0)."""
    return by_text(query("""SELECT condition_id, name, diagnosed_on, notes, icd10_code, is_sensitive FROM conditions
                            WHERE user_id = %s AND is_active = TRUE AND (is_sensitive = FALSE OR %s)""",
                         (user_id, include_private)), "name")


def current_medications(user_id, include_private=True):
    """Medicines and supplements with no end date, or an end date after today
    (a medicine marked "stopped today" is no longer current)."""
    return by_text(query("""SELECT medication_id, name, dose, how_often, kind, reason, start_date, end_date, dose_times, is_sensitive
                            FROM medications WHERE user_id = %s AND (end_date IS NULL OR end_date > %s)
                              AND (is_sensitive = FALSE OR %s)""",
                         (user_id, date.today(), include_private)), "kind", "name")


def user_flags(user_id):
    return condition_flags([c["name"] for c in active_conditions(user_id)])


def heart_risk_for(user, latest, flags, meds):
    """The Framingham 10-year risk with every input shown, or the reason it can't be worked out."""
    by_test = {r["test_id"]: r for r in latest}
    age = calc_age(user["date_of_birth"], date.today())
    if user["gender"] not in ("MALE", "FEMALE"):
        return {"error": "The formula was built separately for men and women, so it cannot be worked out "
                         "for gender Other. Your doctor can estimate your risk."}
    if "heart" in flags:
        return {"error": "You have a heart or stroke condition in your record. This formula is only for people "
                         "without heart disease; your doctor manages your risk directly."}
    if not RISK_AGES[0] <= age <= RISK_AGES[1]:
        return {"error": f"The formula is for ages {RISK_AGES[0]} to {RISK_AGES[1]}."}
    needed = {32: "Total Cholesterol", 33: "HDL Cholesterol", 3: "Systolic Blood Pressure"}
    missing = [(tid, name) for tid, name in needed.items() if tid not in by_test]
    if missing:
        return {"missing": missing}

    tc, hdl, sbp = by_test[32], by_test[33], by_test[3]
    treated = any(is_bp_medicine(m["name"], m["reason"]) for m in meds if m["kind"] == "MEDICINE")
    a1c, fbg = by_test.get(6), by_test.get(5)
    diabetic, why_diabetic = False, "no"
    if "diabetes" in flags:
        diabetic, why_diabetic = True, "yes (in your conditions)"
    elif a1c and to_dec(a1c["val"]) >= Decimal("6.5"):
        diabetic, why_diabetic = True, f"yes (HbA1c {fmt_num(a1c['val'])}%)"
    elif fbg and to_dec(fbg["val"]) >= 126:
        diabetic, why_diabetic = True, f"yes (fasting glucose {fmt_num(fbg['val'])} mg/dL)"
    smoker = user["smoking_status"] == "CURRENT"
    pct = heart_risk(age, user["gender"], tc["val"], hdl["val"], sbp["val"], treated, smoker, diabetic)
    oldest = min(r["test_date"] for r in (tc, hdl, sbp))
    return {
        "percent": pct, "level": risk_level(pct),
        "old": oldest < date.today() - timedelta(days=365),
        "smoking_unknown": user["smoking_status"] is None,
        "inputs": [
            ("Age", f"{age} years", None),
            ("Sex", user["gender"].capitalize(), None),
            ("Total cholesterol", f"{fmt_num(tc['val'])} mg/dL", tc["test_date"]),
            ("HDL cholesterol", f"{fmt_num(hdl['val'])} mg/dL", hdl["test_date"]),
            ("Systolic blood pressure", f"{fmt_num(sbp['val'])} mmHg", sbp["test_date"]),
            ("Taking blood pressure medicine", "yes" if treated else "no", None),
            ("Smoking now", "yes" if smoker else ("not set, counted as no" if user["smoking_status"] is None else "no"), None),
            ("Diabetes", why_diabetic, None),
        ],
    }


def checkups_for(user, latest, flags):
    marks = {}
    for r in query("""SELECT check_key, done_on, next_due FROM checkups_done WHERE user_id = %s
                      ORDER BY done_on DESC, checkup_id DESC""", (user["user_id"],)):
        marks.setdefault(r["check_key"], (r["done_on"], r["next_due"]))
    body = bmi(user["height_cm"], user["weight_kg"])
    return checkup_plan(calc_age(user["date_of_birth"], date.today()), user["gender"], date.today(),
                        {r["test_id"]: (r["test_date"], "BORDER" if r["band_level"] == "BORDER" else r["status"])
                         for r in latest}, marks, flags,
                        user["smoking_status"], body[0] if body else None,
                        {t["test_id"]: t["test_name"] for t in all_tests()})


def record_weight(user_id, day, weight):
    """Put a weight into the daily log for one day (the log keeps the weight history)."""
    row = query_one("SELECT lifestyle_id FROM lifestyle_records WHERE user_id = %s AND record_date = %s",
                    (user_id, day))
    if row:
        execute("UPDATE lifestyle_records SET weight_kg = %s WHERE lifestyle_id = %s", (weight, row["lifestyle_id"]))
    else:
        insert("INSERT INTO lifestyle_records (user_id, record_date, weight_kg) VALUES (%s, %s, %s)",
               (user_id, day, weight))

# ====================================================================== account pages


@app.route("/")
def home():
    return redirect(url_for("dashboard" if "user_id" in session else "login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    error = None
    f = request.form
    if request.method == "POST":
        username = f.get("username", "").strip()
        name = " ".join(f.get("name", "").split())
        password = f.get("password", "")
        gender = f.get("gender", "")
        activity = f.get("activity_level", "Sedentary")
        dob, dob_error = parse_date(f.get("date_of_birth"), "date of birth")

        error = (rate_limited("register") or check_username(username)
                 or (None if 1 <= len(name) <= 100 else "Please enter your name (up to 100 characters).")
                 or dob_error or check_dob(dob)
                 or (None if gender in GENDERS else "Please choose a gender.")
                 or (None if activity in ACTIVITY_LEVELS else "Please choose an activity level.")
                 or check_password(password, username)
                 or (None if password == f.get("confirm_password", "") else "The two passwords do not match.")
                 or (None if f.get("consent") == "yes" else "Please read the privacy notice and tick the box to agree to it."))
        height = weight = None
        if not error:
            height, weight, error = body_metrics(f.get("height_cm"), f.get("weight_kg"))
        if not error and query_one("SELECT user_id FROM users WHERE username = %s", (username,)):
            error = "That username is already taken. Please choose another."

        if not error:
            code = new_recovery_code()
            try:
                new_id = insert("""INSERT INTO users
                          (username, password_hash, recovery_hash, name, date_of_birth, gender,
                           height_cm, weight_kg, activity_level)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                       (username, generate_password_hash(password),
                        generate_password_hash(normalise_code(code)),
                        name, dob, gender, height, weight, activity))
                assign_locker_id(new_id)
                record_consent(new_id, "ACCOUNT", "GIVEN")
                record_consent(new_id, "MEDILOCKER", "GIVEN")
                execute("UPDATE users SET notice_version = %s WHERE user_id = %s", (P.NOTICE_VERSION, new_id))
                commit()
                note_rate("register")
            except mysql.connector.IntegrityError:
                error = "That username is already taken. Please choose another."
            else:
                session.clear()
                flash("Account created! Save your recovery code, then log in.", "success")
                return show_recovery_code(code, username)

    return render_template("register.html", error=error, form=f,
                           genders=GENDERS, activity_levels=ACTIVITY_LEVELS)


@app.route("/recovery-code")
def recovery_code_page():
    code = session.pop("new_recovery_code", None)
    username = session.pop("new_recovery_user", None)
    if not code:
        return redirect(url_for("dashboard" if "user_id" in session else "login"))
    return render_template("recovery_code.html", code=code, username=username)


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    error = None
    username = ""
    next_url = safe_next(request.args.get("next"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = query_one("""SELECT user_id, name, password_hash, failed_logins, locked_until, locker_id, totp_secret, email,
                                   email_verified FROM users WHERE username = %s AND managed_by IS NULL""",
                         (username,)) if username else None

        error = rate_limited("login") or locked_message(user)
        if not error:
            if user and check_password_hash(user["password_hash"], password):
                unlock(user["user_id"])
                if not user["locker_id"]:
                    assign_locker_id(user["user_id"])     # accounts from before MediLocker get theirs now
                commit()
                if user["totp_secret"]:
                    start_ticket("login_2fa", user["user_id"], user["password_hash"], next_url)
                    return redirect(url_for("login_code"))
                return finish_login(user, next_url)
            if user:
                record_failed_attempt(user)
            else:
                check_password_hash(DUMMY_HASH, password)  # same delay as a real check
            note_rate("login")
            error = "Invalid username or password."

    return render_template("login.html", error=error, username=username, next_url=next_url)


DEVICE_COOKIE = "hp_device"
DEVICE_DAYS = 400


def finish_login(user, next_url=None):
    """Start the session. A sign-in from a browser this person never used before gets an email
    (if they have a confirmed address), so a stolen password is noticed (version 4.1)."""
    start_session(user["user_id"], user["name"], user["password_hash"])
    resp = redirect(next_url or url_for("dashboard"))
    token = request.cookies.get(DEVICE_COOKIE, "")
    if len(token) != 43:
        token = secrets.token_urlsafe(32)
    th = hashlib.sha256(token.encode()).hexdigest()
    t = datetime.now().replace(microsecond=0)
    if query_one("SELECT 1 AS x FROM user_devices WHERE user_id = %s AND token_hash = %s", (user["user_id"], th)):
        execute("UPDATE user_devices SET last_seen = %s WHERE user_id = %s AND token_hash = %s", (t, user["user_id"], th))
    else:
        known = query_one("SELECT COUNT(*) AS n FROM user_devices WHERE user_id = %s", (user["user_id"],))["n"]
        execute("INSERT INTO user_devices (user_id, token_hash, first_seen, last_seen) VALUES (%s, %s, %s, %s)",
                (user["user_id"], th, t, t))
        if known and user.get("email") and user.get("email_verified"):
            send_mail(user["email"], "New sign-in to your MediLocker",
                      f"Hello {user['name'].split(' ')[0]},\n\nYour MediLocker account was signed in to from a "
                      f"new browser or device on {t:%d %b %Y at %H:%M}.\n\nIf this was you, there is nothing to do.\n"
                      "If it was not you, change your password now (Profile), turn on two-step sign-in, and "
                      "file a grievance on the Your data rights page.\n", "the new sign-in email")
    commit()
    resp.set_cookie(DEVICE_COOKIE, token, max_age=DEVICE_DAYS * 86400, httponly=True, samesite="Lax",
                    secure=config.SECURE_COOKIES)
    return resp


@app.route("/login/code", methods=["GET", "POST"])
def login_code():
    """Second step of signing in: a code from the authenticator app, an emailed code or a backup code."""
    row, ticket = read_ticket("login_2fa", "user")
    if row is None:
        flash("Please log in again: the sign-in took too long.", "info")
        return redirect(url_for("login"))
    error = locked_message(row) or (rate_limited("code") if request.method == "POST" else None)
    message = None
    f = request.form
    if request.method == "POST" and not error:
        if f.get("action") == "email":
            sent = row["login_code_expires"]
            if not (row["email"] and row["email_verified"]):
                error = "Your account has no confirmed email address. Use the app or a backup code."
            elif sent and sent - timedelta(minutes=LOGIN_CODE_MINUTES - 1) > datetime.now():
                error = "A code was sent less than a minute ago. Check your inbox (and spam folder)."
            else:
                code = new_otp()
                execute("UPDATE users SET login_code_hash = %s, login_code_expires = %s WHERE user_id = %s",
                        (login_code_hash(row["user_id"], code), datetime.now() + timedelta(minutes=LOGIN_CODE_MINUTES), row["user_id"]))
                commit()
                if send_mail(row["email"], f"Your sign-in code: {code}",
                             f"Hello {row['name'].split(' ')[0]},\n\nYour MediLocker sign-in code is {code}.\n"
                             f"It works once, for {LOGIN_CODE_MINUTES} minutes.\n\n"
                             "If you are not signing in right now, someone knows your password: change it in Profile.\n",
                             "the sign-in code"):
                    message = f"We emailed a code to {mask_email(row['email'])}. It works for {LOGIN_CODE_MINUTES} minutes."
                else:
                    error = "The email could not be sent. Use the app or a backup code."
        else:
            how = check_second_step("user", row, f.get("code"))
            if how:
                unlock(row["user_id"])
                commit()
                if how == "backup":
                    left = twofactor.backup_left(query_one("SELECT backup_hashes FROM users WHERE user_id = %s",
                                                           (row["user_id"],))["backup_hashes"])
                    flash(f"Backup code used. You have {left} left; make new ones in Profile → Two-step sign-in.",
                          "info" if left > 2 else "error")
                return finish_login(row, ticket.get("next"))
            record_failed_attempt(row)
            note_rate("code")
            error = (locked_message(query_one("SELECT locked_until FROM users WHERE user_id = %s", (row["user_id"],)))
                     or "That code is not right. Type the newest code from your app, or a backup code.")
    return render_template("login_code.html", error=error, message=message,
                           can_email=bool(row["email"] and row["email_verified"]), action=url_for("login_code"),
                           cancel=url_for("login"), base="base.html")


@app.route("/account/two-step", methods=["GET", "POST"])
@login_required
def two_step():
    user = g.user
    row = second_step_row("user", user["user_id"])
    error = message = codes = None
    if request.method == "POST":
        error, message, codes = two_step_action("user", row, request.form)
        commit()
        if not error and not codes:
            if message:
                flash(message, "success")
            return redirect(url_for("two_step"))
        row = second_step_row("user", user["user_id"])
    return render_template("two_step.html", base="base.html", error=error, message=message, codes=codes,
                           can_turn_off=True, action=url_for("two_step"), staff=False,
                           **two_step_page_data(row, user["username"]))


# ====================================================================== privacy (DPDP Act), version 4.1


@app.route("/privacy")
def privacy_notice():
    return render_template("privacy_hi.html" if g.get("lang") == "hi" else "privacy.html", P=P,
                           emergency_hours=EMERGENCY_HOURS, contact_name=mailer.setting("GRIEVANCE_NAME", "the grievance officer"),
                           contact_email=mailer.setting("GRIEVANCE_EMAIL", ""))


@app.route("/more")
@login_required
def more_page():
    """Everything that is not in the phone's tab bar, as a grouped list (design 6.0)."""
    return render_template("more.html")


@app.route("/leaflet")
def leaflet():
    """The printable patient leaflet for pilot clinics (version 5.0), in English or Hindi."""
    return render_template("leaflet.html", hi=g.get("lang") == "hi")


@app.route("/privacy/update", methods=["GET", "POST"])
@login_required
def notice_update():
    user = g.user
    next_url = safe_next(request.values.get("next"))
    if not P.needs_notice(user["notice_version"]):
        return redirect(next_url or url_for("dashboard"))
    error = None
    if request.method == "POST":
        if request.form.get("consent") != "yes":
            error = "Tick the box to agree, or go to Profile to download your data or delete your account."
        else:
            record_consent(user["user_id"], "ACCOUNT", "GIVEN")
            execute("UPDATE users SET notice_version = %s WHERE user_id = %s", (P.NOTICE_VERSION, user["user_id"]))
            commit()
            flash("Thank you. Your agreement to the privacy notice is recorded.", "success")
            return redirect(next_url or url_for("dashboard"))
    return render_template("notice_update.html", P=P, error=error, next_url=next_url, first=not user["notice_version"])


def set_locker_enabled(user, on):
    """Withdraw or give MediLocker consent. Off: hospitals can't find the person, waiting requests are
    cancelled and open access ends now. No commit."""
    uid = user["user_id"]
    t = datetime.now().replace(microsecond=0)
    execute("UPDATE users SET locker_enabled = %s WHERE user_id = %s", (on, uid))
    record_consent(uid, "MEDILOCKER", "GIVEN" if on else "WITHDRAWN")
    if not on:
        execute("""UPDATE access_requests SET status = 'REVOKED', expires_at = %s, decided_via = 'WITHDRAWN'
                   WHERE patient_id = %s AND status = 'APPROVED' AND expires_at > %s""", (t, uid, t))
        execute("""UPDATE access_requests SET status = 'DENIED', decided_at = %s, decided_via = 'WITHDRAWN', code_hash = NULL
                   WHERE patient_id = %s AND status = 'PENDING'""", (t, uid))


@app.route("/rights", methods=["GET", "POST"])
@login_required
def rights_page():
    """Your data rights: consent, copies, corrections, erasure, a nominee, and grievances."""
    user = g.user
    uid = user["user_id"]
    f = request.form
    errors = {}
    if request.method == "POST":
        action = f.get("action")
        if action in ("locker_off", "locker_on"):
            on = action == "locker_on"
            if not on and not check_password_hash(user["password_hash"], f.get("current_password", "")):
                errors["locker"] = "Your password is not correct."
            elif on and f.get("consent") != "yes":
                errors["locker"] = "Tick the box to agree to MediLocker again."
            else:
                set_locker_enabled(user, on)
                commit()
                flash("MediLocker is on again. Hospitals still need your approval for every request." if on else
                      "MediLocker is off. Hospitals can no longer find your number, and any open access has ended.", "success")
                return redirect(url_for("rights_page") + "#consent")
        elif action == "nominee":
            link_id = f.get("link_id", type=int)
            if link_id:
                ok = query_one("""SELECT link_id FROM guardian_links WHERE link_id = %s AND patient_id = %s AND status = 'ACTIVE'""",
                               (link_id, uid))
                if not ok:
                    errors["nominee"] = "Choose one of your guardians."
            if not errors:
                execute("UPDATE users SET nominee_link_id = %s WHERE user_id = %s", (link_id or None, uid))
                commit()
                flash("Nominee saved." if link_id else "Nominee removed.", "success")
                return redirect(url_for("rights_page") + "#nominee")
        elif action == "grievance":
            category, text = f.get("category", ""), (f.get("text") or "").strip()
            errors["grievance"] = rate_limited("grievance") or P.check_grievance(category, text)
            if not errors["grievance"]:
                del errors["grievance"]
                t = datetime.now().replace(microsecond=0)
                for _ in range(20):
                    ref = P.new_grievance_ref()
                    if not query_one("SELECT 1 AS x FROM grievances WHERE ref = %s", (ref,)):
                        break
                insert("""INSERT INTO grievances (ref, user_id, category, text, status, created_at)
                          VALUES (%s, %s, %s, %s, 'OPEN', %s)""", (ref, uid, category, enc(text), t))
                commit()
                note_rate("grievance")
                to = mailer.setting("GRIEVANCE_EMAIL", "")
                if mailer.valid_email(to):
                    send_mail(to, *P.grievance_email(ref, category, f"{user['name']} ({user['username']})", text, P.reply_due(t)),
                              "the grievance to the grievance officer")
                flash(f"Grievance {ref} received. You will get an answer by {P.reply_due(t):%d %b %Y} at the latest; "
                      "it will appear on this page.", "success")
                return redirect(url_for("rights_page") + "#grievances")
        else:
            abort(400)
    consents = query("SELECT purpose, action, notice_version, at FROM consent_records WHERE user_id = %s ORDER BY at, consent_id", (uid,))
    guardians = query("""SELECT l.link_id, u.name, l.relationship FROM guardian_links l JOIN users u ON u.user_id = l.guardian_user_id
                         WHERE l.patient_id = %s AND l.status = 'ACTIVE' ORDER BY u.name""", (uid,))
    grievances = query("SELECT ref, category, text, status, reply, created_at, answered_at FROM grievances WHERE user_id = %s "
                       "ORDER BY created_at DESC", (uid,))
    for gr in grievances:
        gr["due"] = P.reply_due(gr["created_at"])
    return render_template("rights.html", P=P, user=user, errors=errors, form=f, consents=consents,
                           now_on=P.latest_consents(consents), guardians=guardians, grievances=grievances,
                           contact_email=mailer.setting("GRIEVANCE_EMAIL", ""))


@app.route("/export/everything.json")
@login_required
def export_everything():
    """Everything the app holds about you, in one machine-readable file (DPDP: right of access)."""
    uid = g.user["user_id"]
    rows = lambda sql: query(sql, (uid,))   # noqa: E731
    data = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "account": {k: g.user[k] for k in ("username", "name", "date_of_birth", "gender", "height_cm", "weight_kg",
                                           "activity_level", "smoking_status", "blood_group", "email", "locker_id",
                                           "abha_number", "created_at")},
        "results": rows("""SELECT t.test_name, t.unit, hr.`value`, hr.test_date, hr.remarks FROM health_records hr
                           JOIN test_types t ON t.test_id = hr.test_id WHERE hr.user_id = %s ORDER BY hr.test_date"""),
        "lifestyle": rows("SELECT * FROM lifestyle_records WHERE user_id = %s ORDER BY record_date"),
        "conditions": rows("SELECT name, diagnosed_on, is_active, notes FROM conditions WHERE user_id = %s"),
        "allergies": rows("SELECT substance, reaction, severity FROM allergies WHERE user_id = %s"),
        "medicines": rows("SELECT kind, name, dose, how_often, reason, start_date, end_date FROM medications WHERE user_id = %s"),
        "checkups": rows("SELECT check_key, done_on, next_due, notes FROM checkups_done WHERE user_id = %s"),
        "medilocker": {
            "requests": rows("""SELECT r.created_at, h.name AS hospital, r.purpose, r.purpose_note, r.scopes, r.hours, r.kind,
                                       r.status, r.decided_via, r.decided_at, r.expires_at, r.reason
                                FROM access_requests r JOIN hospitals h ON h.hospital_id = r.hospital_id
                                WHERE r.patient_id = %s ORDER BY r.created_at"""),
            "access_log": rows("""SELECT a.at, h.name AS hospital, s.name AS staff, s.role, a.section FROM access_log a
                                  JOIN hospitals h ON h.hospital_id = a.hospital_id JOIN staff s ON s.staff_id = a.staff_id
                                  WHERE a.patient_id = %s ORDER BY a.at"""),
            "visit_records": rows("""SELECT v.visit_date, h.name AS hospital, s.name AS doctor, v.diagnosis, v.treatment, v.notes,
                                            v.follow_up FROM visit_records v JOIN hospitals h ON h.hospital_id = v.hospital_id
                                     JOIN staff s ON s.staff_id = v.staff_id WHERE v.patient_id = %s ORDER BY v.visit_date"""),
            "reported_history": rows("""SELECT created_at, reporter_type, reporter_name, relationship, category, text, verified_at
                                        FROM reported_history WHERE patient_id = %s ORDER BY created_at"""),
            "guardians": rows("""SELECT u.name, l.relationship, l.status FROM guardian_links l JOIN users u ON u.user_id = l.guardian_user_id
                                 WHERE l.patient_id = %s"""),
            "guardian_of": rows("""SELECT u.name, l.relationship, l.status FROM guardian_links l JOIN users u ON u.user_id = l.patient_id
                                   WHERE l.guardian_user_id = %s"""),
        },
        "consent_records": rows("SELECT purpose, action, notice_version, at FROM consent_records WHERE user_id = %s ORDER BY at"),
        "grievances": rows("SELECT ref, category, text, status, reply, created_at, answered_at FROM grievances WHERE user_id = %s"),
    }
    body = json.dumps(data, indent=2, ensure_ascii=False, default=str)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": f"attachment; filename=health-portfolio-everything-{date.today()}.json"})


@app.route("/logout", methods=["POST"])
def logout():
    end_server_session()
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


RESET_MINUTES = 10


def reset_ticket():
    """After the recovery code was checked, the user has RESET_MINUTES to choose a new
    password. Returns the user row, or None if there is no valid ticket."""
    t = session.get("reset")
    if not t:
        return None
    user = query_one("SELECT user_id, username, name, recovery_hash FROM users WHERE user_id = %s",
                     (t.get("uid"),)) if ticket_alive(t) else None
    # the ticket stops working if the recovery code was changed in the meantime
    if not user or not user["recovery_hash"] or auth_marker(user["recovery_hash"]) != t.get("mark"):
        session.pop("reset", None)
        return None
    return user


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Step 1: username + recovery code. Step 2: the new password."""
    if "user_id" in session:
        return redirect(url_for("profile"))
    error = None
    f = request.form
    step = f.get("step") if request.method == "POST" else None

    if step == "cancel":
        session.pop("reset", None)
        return redirect(url_for("forgot_password"))

    if step == "verify":
        session.pop("reset", None)
        username = f.get("username", "").strip()
        code = normalise_code(f.get("recovery_code"))
        user = query_one("""SELECT user_id, username, recovery_hash, failed_logins, locked_until
                            FROM users WHERE username = %s""", (username,)) if username else None
        if not username or not code:
            error = "Please enter your username and your recovery code."
        else:
            error = rate_limited("forgot") or locked_message(user)
        if not error:
            if user and user["recovery_hash"] and len(code) <= 40 and check_password_hash(user["recovery_hash"], code):
                unlock(user["user_id"])
                commit()
                session["reset"] = {"uid": user["user_id"], "mark": auth_marker(user["recovery_hash"]),
                                    "until": (datetime.now() + timedelta(minutes=RESET_MINUTES)).isoformat()}
                return redirect(url_for("forgot_password"))
            if user:
                record_failed_attempt(user)
            else:
                check_password_hash(DUMMY_HASH, code)  # same delay as a real check
            note_rate("forgot")
            error = "The username or recovery code is not correct. Check for typing mistakes: dashes and spaces do not matter."

    user = reset_ticket()
    if step == "reset":
        if user is None:
            flash(f"The reset took longer than {RESET_MINUTES} minutes or was already used. Please enter your code again.", "error")
            return redirect(url_for("forgot_password"))
        password = f.get("password", "")
        error = (check_password(password, user["username"])
                 or (None if password == f.get("confirm_password", "") else "The two passwords do not match."))
        if not error:
            new_code = new_recovery_code()
            execute("""UPDATE users SET password_hash = %s, recovery_hash = %s,
                              failed_logins = 0, locked_until = NULL
                       WHERE user_id = %s""",
                    (generate_password_hash(password), generate_password_hash(normalise_code(new_code)),
                     user["user_id"]))
            execute("DELETE FROM user_sessions WHERE kind = 'user' AND owner_id = %s", (user["user_id"],))
            commit()
            session.clear()   # also ends the ticket; every other logged-in browser is logged out too
            flash("Password changed. Your old recovery code is used up, so here is a new one.", "success")
            return show_recovery_code(new_code, user["username"])

    return render_template("forgot_password.html", error=error, form=f, reset_user=user,
                           reset_minutes=RESET_MINUTES)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = g.user
    errors = {}
    f = request.form
    if request.method == "POST":
        action = f.get("action")

        if action == "details":
            name = " ".join(f.get("name", "").split())
            gender = f.get("gender", "")
            activity = f.get("activity_level", "")
            smoking = f.get("smoking_status", "") or None
            blood = f.get("blood_group", "") or None
            dob, err = parse_date(f.get("date_of_birth"), "date of birth")
            err = (err or check_dob(dob)
                   or (None if 1 <= len(name) <= 100 else "Please enter your name (up to 100 characters).")
                   or (None if gender in GENDERS else "Please choose a gender.")
                   or (None if activity in ACTIVITY_LEVELS else "Please choose an activity level.")
                   or (None if smoking in SMOKING_STATUSES + (None,) else "Please choose a smoking status.")
                   or (None if blood in BLOOD_GROUPS + (None,) else "Please choose a blood group."))
            height = weight = None
            if not err:
                height, weight, err = body_metrics(f.get("height_cm"), f.get("weight_kg"))
            if not err and dob != user["date_of_birth"]:
                firsts = [query_one(f"SELECT MIN({col}) AS d FROM {table} WHERE user_id = %s", (user["user_id"],))["d"]
                          for table, col in (("health_records", "test_date"), ("lifestyle_records", "record_date"))]
                first = min((d for d in firsts if d is not None), default=None)
                if first and dob > first:
                    err = f"You have entries from {nice_date(first)}, so your date of birth must be before that."
            if err:
                errors["details"] = err
            else:
                execute("""UPDATE users SET name = %s, date_of_birth = %s, gender = %s,
                                  height_cm = %s, weight_kg = %s, activity_level = %s,
                                  smoking_status = %s, blood_group = %s
                           WHERE user_id = %s""",
                        (name, dob, gender, height, weight, activity, smoking, blood, user["user_id"]))
                message = "Profile saved."
                if weight is not None and to_dec(weight) != to_dec(user["weight_kg"] or 0):
                    record_weight(user["user_id"], date.today(), weight)
                    message += " Today's weight was added to your weight history."
                if gender != user["gender"] or dob != user["date_of_birth"]:
                    user.update(gender=gender, date_of_birth=dob)
                    g.pop("ranges", None)
                    refresh_all_alerts(user)
                    message += " Your results and alerts were re-checked against the matching reference ranges."
                commit()
                session["name"] = name
                flash(message, "success")
                return redirect(url_for("profile"))

        elif action == "password":
            current = f.get("current_password", "")
            new = f.get("new_password", "")
            err = (None if check_password_hash(user["password_hash"], current) else "Your current password is not correct.")
            err = err or check_password(new, user["username"]) or (
                None if new == f.get("confirm_password", "") else "The two new passwords do not match.")
            if not err and new == current:
                err = "The new password must be different from the current one."
            if err:
                errors["password"] = err
            else:
                new_hash = generate_password_hash(new)
                execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (new_hash, user["user_id"]))
                commit()
                session["auth"] = auth_marker(new_hash)  # this browser stays logged in, others are logged out
                flash("Password changed. Any other device where you were logged in has been logged out.", "success")
                return redirect(url_for("profile"))

        elif action == "recovery":
            if not check_password_hash(user["password_hash"], f.get("current_password", "")):
                errors["recovery"] = "Your password is not correct."
            else:
                code = new_recovery_code()
                execute("UPDATE users SET recovery_hash = %s WHERE user_id = %s",
                        (generate_password_hash(normalise_code(code)), user["user_id"]))
                commit()
                return show_recovery_code(code, user["username"])

        elif action == "email":
            err, msg = save_email_settings(user, f)
            if err:
                errors["email"] = err
            else:
                flash(msg, "success")
                return redirect(url_for("profile") + "#email")

        elif action == "delete":
            if not check_password_hash(user["password_hash"], f.get("current_password", "")):
                errors["delete"] = "Your password is not correct."
            elif f.get("confirm_text", "").strip().upper() != "DELETE":
                errors["delete"] = "Type DELETE in the box to confirm."
            elif query_one("SELECT 1 AS x FROM users WHERE managed_by = %s", (user["user_id"],)):
                errors["delete"] = ("You look after a child's profile. Hand it over or delete it first "
                                    "(Family), so their record is not left without anyone.")
            else:
                erase_account(user["user_id"])
                commit()
                session.clear()
                flash("Your account and all of its data have been deleted.", "info")
                return redirect(url_for("login"))
        else:
            abort(400)

    if errors.get("email"):
        commit()   # keep a changed address even when its confirmation email could not be sent
    stats = query_one(
        """SELECT (SELECT COUNT(*) FROM health_records WHERE user_id = %s) AS results,
                  (SELECT COUNT(*) FROM lifestyle_records WHERE user_id = %s) AS days""",
        (user["user_id"], user["user_id"]))
    return render_template("profile.html", user=user, errors=errors, form=f, stats=stats, user_two_step=bool(user["two_step"]),
                           age=calc_age(user["date_of_birth"], date.today()),
                           body=bmi(user["height_cm"], user["weight_kg"]),
                           genders=GENDERS, activity_levels=ACTIVITY_LEVELS,
                           smoking_statuses=SMOKING_STATUSES, blood_groups=BLOOD_GROUPS,
                           mail_configured=mailer.is_configured())

# ====================================================================== email and reminders

VERIFY_DAYS = 3
RESEND_MINUTES = 5


def verify_serializer():
    return URLSafeTimedSerializer(app.secret_key, salt="verify-email")


def stop_token(user_id):
    """A link that switches reminders off without logging in (for the bottom of every reminder)."""
    return URLSafeSerializer(app.secret_key, salt="stop-reminders").dumps(user_id)


def send_verification(user, email):
    """Email a confirmation link. Returns (error or None, message)."""
    sent_at = user.get("email_link_sent_at")
    if sent_at and datetime.now() - sent_at < timedelta(minutes=RESEND_MINUTES):
        wait = RESEND_MINUTES - int((datetime.now() - sent_at).total_seconds() // 60)
        return f"A confirmation link was sent a moment ago. You can ask for another in {wait} minute{'s' if wait != 1 else ''}.", None
    token = verify_serializer().dumps({"u": user["user_id"], "e": email.lower()})
    subject, body = reminders.verification_email(user["name"].split(" ")[0],
                                                 url_for("verify_email", token=token, _external=True))
    status = send_mail(email, subject, body, "the confirmation email")
    if status is None:
        return "The confirmation email could not be sent. Check the mail server settings (SMTP_) and try again.", None
    execute("UPDATE users SET email_link_sent_at = %s WHERE user_id = %s", (datetime.now(), user["user_id"]))
    msg = f"We sent a confirmation link to {email}. Open it within {VERIFY_DAYS} days to switch reminders on."
    if status == "saved":
        msg += " (No mail server is set up yet, so the email was saved in the outbox folder instead of being sent.)"
    return None, msg


def save_email_settings(user, f):
    """Profile form "Email and reminders". Returns (error, message). Records switching reminders on or off
    as consent given or withdrawn (version 4.1)."""
    before = bool(user["reminders_enabled"])
    result = _save_email_settings(user, f)
    after = query_one("SELECT reminders_enabled FROM users WHERE user_id = %s", (user["user_id"],))
    if after and bool(after["reminders_enabled"]) != before:
        record_consent(user["user_id"], "REMINDERS", "GIVEN" if after["reminders_enabled"] else "WITHDRAWN")
        commit()
    return result


def _save_email_settings(user, f):
    uid = user["user_id"]
    if f.get("step") == "resend":
        if not user["email"] or user["email_verified"]:
            return "There is no unconfirmed email to send a link to.", None
        err, msg = send_verification(user, user["email"])
        commit()
        return err, msg
    text = (f.get("email") or "").strip()
    wants = f.get("reminders") == "1"
    if not text:
        execute("""UPDATE users SET email = NULL, email_verified = FALSE, reminders_enabled = FALSE
                   WHERE user_id = %s""", (uid,))
        commit()
        return None, "Email removed. No reminders will be sent."
    email = mailer.valid_email(text)
    if not email:
        return "Please enter a valid email address, like name@example.com.", None
    if (user["email"] or "").lower() != email.lower():
        execute("""UPDATE users SET email = %s, email_verified = FALSE, reminders_enabled = %s
                   WHERE user_id = %s""", (email, wants, uid))
        user.update(email=email, email_verified=False)
        err, msg = send_verification(user, email)
        commit()
        return err, msg
    execute("UPDATE users SET reminders_enabled = %s WHERE user_id = %s", (wants, uid))
    commit()
    if not wants:
        return None, "Reminders switched off."
    if not user["email_verified"]:
        return None, "Saved. Reminders start once you open the confirmation link we emailed you."
    return None, "Reminders switched on: at most one email a week, only when something is due."


@app.route("/email/verify/<token>")
def verify_email(token):
    """The link in the confirmation email. Works without being logged in."""
    try:
        data = verify_serializer().loads(token, max_age=VERIFY_DAYS * 86400)
    except BadSignature:   # includes an expired link
        return render_template("notice.html", title="This link does not work",
                               message=f"The confirmation link is wrong or more than {VERIFY_DAYS} days old. "
                                       "Open Profile and press \"Send the link again\"."), 400
    user = query_one("SELECT user_id, email FROM users WHERE user_id = %s", (data.get("u"),))
    if not user or (user["email"] or "").lower() != data.get("e"):
        return render_template("notice.html", title="This link is out of date",
                               message="The email address was changed after this link was sent. Use the newest link."), 400
    execute("UPDATE users SET email_verified = TRUE WHERE user_id = %s", (user["user_id"],))
    commit()
    return render_template("notice.html", title="Email confirmed",
                           message=f"Thank you. {user['email']} is confirmed. If you ticked \"Email me reminders\", "
                                   "they are now switched on.")


@app.route("/reminders/stop/<token>", methods=["GET", "POST"])
def stop_reminders(token):
    """The link at the bottom of every reminder. Asks first, so a mail scanner opening the link changes nothing."""
    try:
        uid = URLSafeSerializer(app.secret_key, salt="stop-reminders").loads(token)
    except BadSignature:
        abort(404)
    if request.method == "POST":
        execute("UPDATE users SET reminders_enabled = FALSE WHERE user_id = %s", (uid,))
        commit()
        return render_template("notice.html", title="Reminders stopped",
                               message="You will get no more reminder emails. You can switch them on again in Profile.")
    return render_template("notice.html", title="Stop reminder emails?",
                           message="Press the button to stop all MediLocker reminder emails.",
                           confirm_label="Stop reminder emails")

# ====================================================================== install on a phone, health check


@app.route("/manifest.webmanifest")
def manifest():
    """Lets phones and computers install the app (Add to Home screen)."""
    icon = lambda size, purpose="any": {"src": url_for("static", filename=f"icons/icon-{size}{'-maskable' if purpose == 'maskable' else ''}.png"),
                                        "sizes": f"{size}x{size}", "type": "image/png", "purpose": purpose}
    data = {"name": "MediLocker", "short_name": "MediLocker", "start_url": "/dashboard", "scope": "/",
            "display": "standalone", "background_color": "#f2f2f7", "theme_color": "#0b7a6f",
            "description": "Your lab results, check-ups and health record in one place.",
            "icons": [icon(192), icon(512), icon(512, "maskable")]}
    return Response(json.dumps(data), mimetype="application/manifest+json")


@app.route("/sw.js")
def service_worker():
    """The service worker must be served from the top of the site to look after every page."""
    return send_from_directory(app.static_folder, "js/sw.js", mimetype="application/javascript")


@app.route("/offline")
def offline():
    """Shown by the service worker when there is no connection. Holds no personal data."""
    return render_template("offline.html")


@app.route("/healthz")
def healthz():
    """For the host's health check: "ok" when the app and the database answer."""
    query_one("SELECT 1 AS ok")
    return Response("ok", mimetype="text/plain")

# ====================================================================== dashboard


@app.route("/dashboard")
@login_required
def dashboard():
    user = g.user
    rows = user_records(user)
    latest = latest_per_test(rows)
    counts = {s: 0 for s in STATUSES}
    for r in latest:
        counts[r["status"]] += 1
    attention = sorted((r for r in latest if r["status"] in ("LOW", "HIGH")),
                       key=lambda r: r["test_date"], reverse=True)
    borderline = sum(1 for r in latest if r["band_level"] == "BORDER")
    old_cutoff = date.today() - timedelta(days=365)
    stale = [r for r in latest if r["test_date"] < old_cutoff]
    by_category = {}
    for r in sorted(latest, key=lambda r: (r["category_id"], r["test_id"])):
        by_category.setdefault(r["category_name"], []).append(r)
    due = [c for c in checkups_for(user, latest, user_flags(user["user_id"]))
           if c["state"] in ("overdue", "missing", "soon")]

    return render_template(
        "dashboard.html", user=user, total_records=len(rows), tests_tracked=len(latest),
        counts=counts, borderline=borderline, attention=attention, stale=stale, by_category=by_category,
        recent=rows[:5], body=bmi(user["height_cm"], user["weight_kg"]),
        week=lifestyle_summary(user, 7), due=due[:5], due_total=len(due),
        needs_recovery_code=(not user["recovery_hash"]) and not user.get("managed_by"),
        greeting=greeting_for(datetime.now().hour), ring=in_range_ring(counts, len(latest)),
        last_result=max((r["test_date"] for r in latest), default=None))


def greeting_for(hour):
    return "Good morning" if 5 <= hour < 12 else "Good afternoon" if 12 <= hour < 17 else "Good evening"


RING_LENGTH = 263.89          # the circumference of the ring on Today (radius 42 in a 100 x 100 box)


def in_range_ring(counts, tracked):
    """The ring on Today: the share of latest results inside their range (design 6.0)."""
    if not tracked:
        return None
    share = counts["NORMAL"] / tracked
    return {"dash": round(share * RING_LENGTH, 1), "length": RING_LENGTH, "pct": round(share * 100),
            "in_range": counts["NORMAL"], "off": counts["LOW"] + counts["HIGH"]}

# ====================================================================== health data


def day_error(d, user, what="date", allow_future=False):
    """A date someone typed must be on or after their birth, and (usually) not in the future."""
    if not allow_future and d > date.today():
        return f"The {what} cannot be in the future."
    if d < user["date_of_birth"]:
        return f"The {what} cannot be before your date of birth."
    return None


def tests_grouped():
    """All tests, by category, in the order of the lab report form."""
    grouped = {}
    for t in all_tests():
        grouped.setdefault(t["category_name"], []).append(t)
    return grouped


def read_result_form(f, user, tests, edit_record=None):
    """Validate the add / edit form. Returns (data, error, warnings)."""
    if edit_record:
        test = tests.get(edit_record["test_id"])
    else:
        try:
            test = tests.get(int(f.get("test_id", "")))
        except ValueError:
            test = None
    if test is None:
        return None, "Please choose a test.", []

    raw, pair = f.get("value"), None
    bp = report_reader.split_bp(raw) if test["test_id"] in (3, 4) and not edit_record else None
    if bp:                               # version 5.0: blood pressure typed once as 120/80
        test, raw = tests[3], bp[0]
        pair, err = parse_decimal(bp[1], "Diastolic value", Decimal(0), MAX_VALUE, places=3, required=True)
        err = err or hard_limit_error(4, pair)
        if err:
            return None, err, []
    value, err = parse_decimal(raw, "Value", Decimal(0), MAX_VALUE, places=3, required=True)
    if err:
        return None, err, []
    if pair is not None and pair >= value:
        return None, "In 120/80 the first number (systolic) is the bigger one. Check the order.", []
    note = None
    unit_alt = (f.get("unit_alt") or "").strip()
    if unit_alt and unit_alt != test["unit"]:  # version 5.0: the value was typed in another unit
        if unit_alt not in report_reader.alt_units(test["test_id"]):
            return None, f"The app can't convert {unit_alt} for {test['test_name']}. Choose {test['unit']}.", []
        value, note = report_reader.convert(test["test_id"], value, unit_alt.lower())
    err = hard_limit_error(test["test_id"], value)
    if err:
        return None, err, []

    test_date, err = parse_date(f.get("test_date"), "test date")
    err = err or day_error(test_date, user, "test date")
    if err:
        return None, err, []

    remarks = (join_remarks(note or "", " ".join(f.get("remarks", "").split())) or "")[:255] or None
    probe = evaluate({"test_id": test["test_id"], "val": value, "test_date": test_date}, user)
    warnings = []
    w = unit_warning(test["test_id"], value, probe["low"], probe["high"])
    if w:
        warnings.append(w)
    data = {"test": test, "value": value, "test_date": test_date, "remarks": remarks}
    if pair is not None:
        data["pair"] = pair
    return data, None, warnings


def confirm_key(data):
    return f"{data['test']['test_id']}|{data['value']}|{data['test_date']}"


def save_result(user, data, record_id=None):
    """Insert or update one result and bring its alerts up to date, WITHOUT committing
    (so a whole lab report can be saved in one transaction). Returns what happened."""
    uid, test = user["user_id"], data["test"]
    before = latest_record_id(uid, test["test_id"])

    if record_id is None:
        existing = query_one("""SELECT record_id, `value` AS val FROM health_records
                                WHERE user_id = %s AND test_id = %s AND test_date = %s""",
                             (uid, test["test_id"], data["test_date"]))
    else:
        existing = query_one("SELECT record_id, `value` AS val, test_date FROM health_records WHERE record_id = %s",
                             (record_id,))

    if existing:
        record_id = existing["record_id"]
        value_changed = (to_dec(existing["val"]) != data["value"]
                         or existing.get("test_date", data["test_date"]) != data["test_date"])
        execute("UPDATE health_records SET `value` = %s, test_date = %s, remarks = %s WHERE record_id = %s",
                (data["value"], data["test_date"], enc(data["remarks"]), record_id))
        verb = "Updated"
    else:
        record_id = insert("""INSERT INTO health_records (user_id, test_id, `value`, test_date, remarks)
                              VALUES (%s, %s, %s, %s, %s)""",
                           (uid, test["test_id"], data["value"], data["test_date"], enc(data["remarks"])))
        value_changed = True
        verb = "Saved"

    closed, alert_action = refresh_test_alerts(user, test, before_latest_id=before,
                                               changed_record_id=record_id, value_changed=value_changed)
    probe = evaluate({"test_id": test["test_id"], "val": data["value"], "test_date": data["test_date"]}, user)
    return {"record_id": record_id, "verb": verb, "closed": closed, "alert_action": alert_action,
            "status": probe["status"], "low": probe["low"], "high": probe["high"],
            "is_latest": latest_record_id(uid, test["test_id"]) == record_id}


def store_result(user, data, record_id=None):
    """Save one result, commit, and tell the user how it went (a warning when it is LOW or HIGH)."""
    test = data["test"]
    res = save_result(user, data, record_id)
    commit()
    msg = f"{res['verb']}: {test['test_name']} = {fmt_num(data['value'])} {test['unit']} → {res['status']}"
    if res["status"] != "NO RANGE":
        msg += f" (reference range {range_text(res['low'], res['high'])})"
    msg += "."
    if res["alert_action"] == "created":
        msg += " An alert was created."
    elif res["alert_action"] in ("updated", "reopened"):
        msg += f" The alert for this test was {res['alert_action']}."
    if res["closed"]:
        msg += f" {res['closed']} earlier alert{'s were' if res['closed'] > 1 else ' was'} closed."
    if not res["is_latest"]:
        msg += " (You have a newer result for this test, so this one does not change your alerts.)"
    flash(msg, "warning" if res["status"] in ("LOW", "HIGH") else "success")


def plural(n, word, many=None):
    return f"{n} {word if n == 1 else (many or word + 's')}"


def join_remarks(shared, own):
    """The lab name typed once at the top plus the note on one row."""
    if shared and own and shared.lower() not in own.lower():
        return f"{shared} · {own}"[:255]
    return (own or shared or "")[:255] or None


def bulk_confirm_key(test_date, items):
    """Fingerprint of a whole lab report, so "Save anyway" only confirms exactly what was shown."""
    raw = test_date.isoformat() + ";" + ";".join(
        f"{d['test']['test_id']}={d['value']}" for d in sorted(items, key=lambda d: d["test"]["test_id"]))
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


@app.route("/health/lab-report", methods=["GET", "POST"])
@login_required
def lab_report():
    """Type a whole lab report (many tests, one date) in one go."""
    user = g.user
    uid = user["user_id"]
    tests = tests_by_id()
    values, notes, row_errors, row_warnings = {}, {}, {}, {}
    error, confirm, loaded = None, None, None
    lab = ""

    if request.method == "GET":
        d, _ = parse_date(request.args.get("date"))
        if d and (d > date.today() or d < user["date_of_birth"]):
            d = None
        form_date = (d or date.today()).isoformat()
        if d:
            saved = query("""SELECT test_id, `value` AS val, remarks FROM health_records
                             WHERE user_id = %s AND test_date = %s""", (uid, d))
            for r in saved:
                values[r["test_id"]] = plain_num(r["val"])
                notes[r["test_id"]] = r["remarks"] or ""
            loaded = d if saved else None
    else:
        f = request.form
        form_date = f.get("test_date", "").strip()
        lab = " ".join(f.get("lab", "").split())[:120]
        for tid in tests:
            values[tid] = f.get(f"v-{tid}", "").strip()[:20]
            notes[tid] = " ".join(f.get(f"n-{tid}", "").split())[:255]
        loaded, _ = parse_date(f.get("loaded"))
        bp = report_reader.split_bp(values.get(3))
        if bp and not values.get(4):         # version 5.0: 120/80 in the systolic box fills both
            values[3], values[4] = bp
        for tid in tests:                    # version 5.0: a value typed in another unit is converted
            alt = (f.get(f"u-{tid}") or "").strip()
            if alt and values[tid] and alt in report_reader.alt_units(tid):
                v, err_ = parse_decimal(values[tid], "Value", Decimal(0), MAX_VALUE, places=3)
                if not err_ and v is not None:
                    v2, conv = report_reader.convert(tid, v, alt.lower())
                    values[tid] = plain_num(v2)
                    notes[tid] = (join_remarks(conv, notes[tid]) or "")[:255]

        test_date, error = parse_date(form_date, "report date")
        error = error or day_error(test_date, user, "report date")
        filled = [tid for tid in tests if values[tid]]
        if not error and not filled:
            error = "Type at least one value. Leave the boxes empty for tests that are not on your report."

        items = []
        if not error:
            existing = {r["test_id"]: r for r in query(
                """SELECT test_id, `value` AS val, remarks FROM health_records
                   WHERE user_id = %s AND test_date = %s""", (uid, test_date))}
            for tid in filled:
                data, err, warns = read_result_form(
                    {"test_id": str(tid), "value": values[tid], "test_date": form_date,
                     "remarks": join_remarks(lab, notes[tid]) or ""}, user, tests)
                if err:
                    row_errors[tid] = err
                    continue
                old = existing.get(tid)
                if old and to_dec(old["val"]) == data["value"] and (old["remarks"] or None) == data["remarks"]:
                    data["unchanged"] = True
                    warns = []   # it was checked when it was first saved
                elif old and to_dec(old["val"]) != data["value"]:
                    warns.append(f"Replaces the {fmt_num(old['val'])} {data['test']['unit']} already saved "
                                 f"for {nice_date(test_date)}.")
                if warns:
                    row_warnings[tid] = warns
                items.append(data)

            if row_errors:
                error = (f"{plural(len(row_errors), 'value needs', 'values need')} fixing "
                         "(marked in red below). Nothing has been saved yet.")
            elif row_warnings and f.get("confirmed") != bulk_confirm_key(test_date, items):
                confirm = bulk_confirm_key(test_date, items)
            else:
                to_save = [d for d in items if not d.get("unchanged")]
                if not to_save:
                    flash(f"Nothing changed: all {plural(len(items), 'value')} were already saved for "
                          f"{nice_date(test_date)}.", "info")
                    return redirect(url_for("health_data", date=test_date.isoformat()))
                counts = {s: 0 for s in STATUSES}
                new = updated = alerts = closed = older = 0
                for data in to_save:
                    res = save_result(user, data)
                    counts[res["status"]] += 1
                    new += res["verb"] == "Saved"
                    updated += res["verb"] == "Updated"
                    alerts += res["alert_action"] in ("created", "updated", "reopened")
                    closed += res["closed"]
                    older += not res["is_latest"]
                commit()   # all or nothing: every result of the report is saved together

                parts = [text for n, text in ((new, f"{plural(new, 'new result')} saved"),
                                              (updated, f"{plural(updated, 'result')} updated")) if n]
                msg = f"Lab report for {nice_date(test_date)}: {' and '.join(parts)}"
                if len(items) > len(to_save):
                    msg += f" ({len(items) - len(to_save)} unchanged)"
                summary = [f"{counts['NORMAL']} in range"] + [
                    f"{counts[s]} {word}" for s, word in (("LOW", "low"), ("HIGH", "high"), ("NO RANGE", "without a range"))
                    if counts[s]]
                msg += ". " + ", ".join(summary) + "."
                if alerts:
                    msg += f" {plural(alerts, 'alert')} opened or updated."
                if closed:
                    msg += f" {plural(closed, 'earlier alert')} closed."
                if older:
                    msg += (f" {plural(older, 'test')} already had a newer result, so "
                            f"{'it does' if older == 1 else 'they do'} not change your alerts.")
                flash(msg, "warning" if counts["LOW"] or counts["HIGH"] else "success")
                return redirect(url_for("health_data", date=test_date.isoformat()))

    return render_lab_report(user, values, notes, lab, form_date, loaded, row_errors, row_warnings, error, confirm)


def render_lab_report(user, values, notes, lab, form_date, loaded=None, row_errors=None, row_warnings=None,
                      error=None, confirm=None, imported=None):
    """The lab report form, shared by "Add a full lab report" and "Read a PDF report"."""
    last = {r["test_id"]: r for r in latest_per_test(user_records(user))}   # the "last result" column
    report_dates = query("""SELECT test_date, COUNT(*) AS n FROM health_records WHERE user_id = %s
                            GROUP BY test_date ORDER BY test_date DESC LIMIT 60""", (user["user_id"],))
    return render_template(
        "lab_report.html", grouped=tests_grouped(), values=values, notes=notes, lab=lab, form_date=form_date,
        loaded=loaded, last=last, row_errors=row_errors or {}, row_warnings=row_warnings or {}, error=error,
        confirm=confirm, report_dates=report_dates, test_info=test_info_for_js(user),
        filled_count=sum(1 for v in values.values() if v), imported=imported)


def import_fhir(user, data, source):
    """Lab values from a FHIR Bundle (another app, a lab, a hospital) into the lab report form for checking.
    Only observations with a LOINC code the app knows, in the app's unit, are used. Nothing is saved here."""
    def page(error):
        return render_template("import_report.html", error=error, pasted="", max_mb=IMPORT_MAX_BYTES // (1024 * 1024))
    if len(data) > IMPORT_MAX_BYTES:
        return page("That file is too big.")
    try:
        bundle = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        return page("That file is not valid JSON. Choose a FHIR file (.json) or a lab report PDF.")
    found, skipped = fhir_export.read_observations(bundle)
    if not found:
        return page("No lab values the app knows were found in that FHIR file." + (" " + "; ".join(skipped[:5]) if skipped else ""))
    newest = max((d for _, d, _ in found.values() if d), default=None)
    tests = tests_by_id()
    items = []
    for tid, (val, day, name) in sorted(found.items()):
        if newest and day and day != newest:
            skipped.append(f"{name}: from {day}, an older date (add it on its own date)")
            continue
        try:
            dec = Decimal(val)
        except (InvalidOperation, ValueError):
            dec = None
        if dec is None or not dec.is_finite() or dec < 0 or tid not in tests:
            skipped.append(f"{name}: the value {val!r} can't be read")
            continue
        items.append({"test_id": tid, "value": dec, "note": f"LOINC {STD.LOINC[tid][0]}", "line": name, "test": tests[tid]})
    if not items:
        return page("No usable lab values were found in that FHIR file. " + "; ".join(skipped[:5]))
    return show_imported(user, items, source, date.fromisoformat(newest) if newest else None,
                         form_note="From a FHIR file", skipped=skipped)


def show_imported(user, items, source, day, form_note=None, skipped=None):
    """Values read from a file, filled into the lab report form for the person to check. Nothing is saved here.
    form_note: the note put in every row (otherwise each item's own note)."""
    values = {tid: "" for tid in tests_by_id()}
    notes = dict(values)
    for it in items:
        values[it["test_id"]] = plain_num(it["value"])
        notes[it["test_id"]] = form_note or it["note"] or ""
    imported = {"source": source, "found": items, "date": day, "skipped": skipped}
    return render_lab_report(user, values, notes, "", (day or date.today()).isoformat(), imported=imported)


@app.route("/health/import", methods=["GET", "POST"])
@login_required
def import_report():
    """Read the values out of a lab report PDF (or pasted text) and fill in the lab report form.
    Nothing is saved here: the person checks the filled-in form and presses Save there.
    The file is read in memory and never stored."""
    user = g.user
    error, pasted = None, ""
    if request.method == "POST":
        upload = request.files.get("report")
        pasted = (request.form.get("text") or "")[:report_reader.MAX_TEXT]
        source = None
        if upload and upload.filename:
            data = upload.read(IMPORT_MAX_BYTES + 1)
            if upload.filename.lower().endswith(".json") or data.lstrip()[:1] == b"{":
                return import_fhir(user, data, upload.filename[:80])      # version 4.2: a FHIR file
            text, error = report_reader.pdf_text(data)
            source = upload.filename[:80]
        elif pasted.strip():
            text, source = pasted, "the text you pasted"
        else:
            error = "Choose a PDF file, or paste the text of your report."
        if not error:
            found = report_reader.read_report(text, user["date_of_birth"], date.today())
            if not found["items"]:
                error = (f"No test results were recognised in {source}. If it is a scan or photo, the app cannot read it yet; "
                         "otherwise the report may use names the app does not know. You can type the values on the lab report page.")
            else:
                tests = tests_by_id()
                return show_imported(user, [dict(it, test=tests[it["test_id"]]) for it in found["items"]],
                                     source, found["date"])
    return render_template("import_report.html", error=error, pasted=pasted,
                           max_mb=IMPORT_MAX_BYTES // (1024 * 1024))


@app.route("/health", methods=["GET", "POST"])
@login_required
def health_data():
    user = g.user
    tests = tests_by_id()
    error, warnings, confirm = None, [], None
    form = request.form if request.method == "POST" else {"test_id": request.args.get("add", "")}

    if request.method == "POST":
        data, error, warnings = read_result_form(request.form, user, tests)
        if not error:
            existing = query_one("""SELECT `value` AS val FROM health_records
                                    WHERE user_id = %s AND test_id = %s AND test_date = %s""",
                                 (user["user_id"], data["test"]["test_id"], data["test_date"]))
            if existing and to_dec(existing["val"]) != data["value"]:
                warnings.append(f"You already have {data['test']['test_name']} = {fmt_num(existing['val'])} "
                                f"{data['test']['unit']} on {nice_date(data['test_date'])}. "
                                f"Saving will replace it with {fmt_num(data['value'])}.")
            if warnings and request.form.get("confirmed") != confirm_key(data):
                confirm = confirm_key(data)  # show the warnings and a "Save anyway" button
            else:
                store_result(user, data)
                if data.get("pair") is not None:         # 120/80: the diastolic value too
                    store_result(user, dict(data, test=tests[4], value=data["pair"]))
                return redirect(url_for("health_data"))

    rows = user_records(user)
    f_test = request.args.get("test", type=int)
    f_status = request.args.get("status", "")
    f_date, _ = parse_date(request.args.get("date"))
    shown = [r for r in rows
             if (not f_test or r["test_id"] == f_test) and (f_status not in STATUSES or r["status"] == f_status)
             and (not f_date or r["test_date"] == f_date)]
    page_rows, pager = paginate(shown, request.args.get("page", 1, type=int))
    used_tests = sorted({(r["test_id"], r["test_name"]) for r in rows}, key=lambda x: x[1])
    return render_template(
        "health_data.html", grouped=tests_grouped(), records=page_rows, pager=pager, any_records=bool(rows),
        used_tests=used_tests, f_test=f_test, f_status=f_status, f_date=f_date, statuses=STATUSES,
        error=error, warnings=warnings, confirm=confirm, form=form,
        test_info=test_info_for_js(user), alt_unit_labels=report_reader.ALL_ALT_UNITS)


@app.route("/health/<int:record_id>/edit", methods=["GET", "POST"])
@login_required
def edit_health_record(record_id):
    user = g.user
    rec = query_one("""SELECT hr.record_id, hr.test_id, t.test_name, t.unit, hr.`value` AS val,
                              hr.test_date, hr.remarks
                       FROM health_records hr JOIN test_types t ON t.test_id = hr.test_id
                       WHERE hr.record_id = %s AND hr.user_id = %s""", (record_id, user["user_id"]))
    if rec is None:
        abort(404)
    error, warnings, confirm = None, [], None
    form = request.form if request.method == "POST" else {
        "value": plain_num(rec["val"]), "test_date": rec["test_date"].isoformat(),
        "remarks": rec["remarks"] or ""}

    if request.method == "POST":
        data, error, warnings = read_result_form(request.form, user, tests_by_id(), edit_record=rec)
        if not error and data["test_date"] != rec["test_date"]:
            clash = query_one("""SELECT record_id FROM health_records
                                 WHERE user_id = %s AND test_id = %s AND test_date = %s AND record_id <> %s""",
                              (user["user_id"], rec["test_id"], data["test_date"], record_id))
            if clash:
                error = (f"You already have a {rec['test_name']} result on {nice_date(data['test_date'])}. "
                         "Edit or delete that one instead.")
        if not error:
            if warnings and request.form.get("confirmed") != confirm_key(data):
                confirm = confirm_key(data)
            else:
                store_result(user, data, record_id=record_id)
                return redirect(url_for("health_data"))

    return render_template("health_edit.html", rec=rec, form=form, error=error, warnings=warnings,
                           confirm=confirm, test_info=test_info_for_js(user))


@app.route("/health/<int:record_id>/delete", methods=["POST"])
@login_required
def delete_health_record(record_id):
    user = g.user
    rec = query_one("SELECT record_id, test_id FROM health_records WHERE record_id = %s AND user_id = %s",
                    (record_id, user["user_id"]))
    if rec is None:
        flash("That result was not found. It may already have been deleted.", "error")
        return redirect(url_for("health_data"))
    test = tests_by_id()[rec["test_id"]]
    before = latest_record_id(user["user_id"], rec["test_id"])
    execute("DELETE FROM health_alerts WHERE record_id = %s AND user_id = %s", (record_id, user["user_id"]))
    execute("DELETE FROM health_records WHERE record_id = %s AND user_id = %s", (record_id, user["user_id"]))
    _, action = refresh_test_alerts(user, test, before_latest_id=before)
    commit()
    msg = f"{test['test_name']} result deleted."
    if action in ("created", "reopened", "updated"):
        msg += " Your previous result for this test is now the latest, and its alert is open again."
    flash(msg, "success")
    return redirect(back_to_same_page(url_for("health_data")))


def back_to_same_page(default):
    """Return to the page the button was on (keeps filters and page number), if it was ours."""
    parts = urlsplit(request.referrer or "")
    if parts.netloc == request.host and safe_next(parts.path):
        # "edit=..." pointed at the item that may just have been deleted
        args = [(k, v) for k, v in parse_qsl(parts.query) if k != "edit"]
        return parts.path + ("?" + urlencode(args) if args else "")
    return default

# ====================================================================== history


@app.route("/history")
@login_required
def history_page():
    user = g.user
    tests = query("""SELECT DISTINCT t.test_id, t.test_name, t.unit
                     FROM health_records hr JOIN test_types t ON t.test_id = hr.test_id
                     WHERE hr.user_id = %s ORDER BY t.test_name""", (user["user_id"],))
    tid = request.args.get("test_id", type=int)
    selected = next((t for t in tests if t["test_id"] == tid), None)
    rows, summary, chart, med_events, egfr = [], None, None, [], None

    if selected:
        rows = query("""SELECT record_id, test_id, `value` AS val, test_date, remarks
                        FROM health_records WHERE user_id = %s AND test_id = %s
                        ORDER BY test_date ASC, record_id ASC""", (user["user_id"], tid))
        for r in rows:
            evaluate(r, user)
        add_changes(rows)
        first, last = rows[0], rows[-1]
        vals = [to_dec(r["val"]) for r in rows]
        summary = {"count": len(rows), "first": first, "last": last,
                   "overall": to_dec(last["val"]) - to_dec(first["val"]),
                   "lowest": min(vals), "highest": max(vals),
                   "in_range": sum(1 for r in rows if r["status"] == "NORMAL")}
        chart = build_chart([(r["test_date"], r["val"], r["status_cls"]) for r in rows],
                            last["low"], last["high"])
        # medicines started or stopped while these results were taken
        meds = query("""SELECT name, dose, start_date, end_date FROM medications
                        WHERE user_id = %s AND ((start_date BETWEEN %s AND %s) OR (end_date BETWEEN %s AND %s))""",
                     (user["user_id"], first["test_date"], last["test_date"], first["test_date"], last["test_date"]))
        for m in meds:
            for when, verb in ((m["start_date"], "started"), (m["end_date"], "stopped")):
                if when and first["test_date"] <= when <= last["test_date"]:
                    med_events.append({"date": when, "text": f"{m['name']}{' ' + m['dose'] if m['dose'] else ''} {verb}"})
        med_events.sort(key=lambda e: e["date"])
        if tid == 36:   # creatinine: the estimated GFR from the newest value
            egfr = egfr_ckd_epi_2021(last["val"], calc_age(user["date_of_birth"], last["test_date"]), user["gender"])
        rows.reverse()

    metric = request.args.get("metric", "")
    life_rows, life_summary, life_chart = [], None, None
    if metric in LIFESTYLE_METRICS:
        m = user_metrics(user)[metric]
        # the column name comes from the fixed LIFESTYLE_METRICS whitelist, never from the user
        life_rows = query(f"""SELECT record_date, {metric} AS val FROM lifestyle_records
                              WHERE user_id = %s AND {metric} IS NOT NULL
                              ORDER BY record_date ASC""", (user["user_id"],))
        if life_rows:
            add_changes(life_rows)
            vals = [to_dec(r["val"]) for r in life_rows]
            for r in life_rows:
                r["state"] = lifestyle_state(m, r["val"]) or "none"
            life_summary = {"count": len(vals), "latest": life_rows[-1],
                            "average": sum(vals) / len(vals), "lowest": min(vals), "highest": max(vals),
                            "on_target": sum(1 for r in life_rows if r["state"] == "ok")}
            life_chart = build_chart([(r["record_date"], r["val"], r["state"]) for r in life_rows[-90:]],
                                     m["target"] if m["target"] is not None else (0 if m["kind"] == "max" else None),
                                     m.get("target_max"))
            life_rows.reverse()

    return render_template("history.html", tests=tests, selected=selected, rows=rows, summary=summary,
                           chart=chart, med_events=med_events, egfr=egfr,
                           metric=metric if metric in LIFESTYLE_METRICS else "",
                           life_rows=life_rows, life_summary=life_summary, life_chart=life_chart)

# ====================================================================== lifestyle


@app.route("/lifestyle", methods=["GET", "POST"])
@login_required
def lifestyle_page():
    user = g.user
    uid = user["user_id"]
    error = None
    editing = None
    form = request.form

    if request.method == "GET" and request.args.get("edit"):
        d, _ = parse_date(request.args.get("edit"))
        editing = d and query_one("SELECT * FROM lifestyle_records WHERE user_id = %s AND record_date = %s", (uid, d))
        if editing:
            form = {"record_date": d.isoformat(), "notes": editing["notes"] or ""}
            for key, m in LIFESTYLE_METRICS.items():
                form[key] = "" if editing[key] is None else plain_num(editing[key])
        else:
            flash("There is no entry for that date.", "error")

    if request.method == "POST":
        mode = "edit" if request.form.get("mode") == "edit" else "add"
        values, error = parse_lifestyle(request.form)
        notes = " ".join(request.form.get("notes", "").split())[:255] or None
        rec_date, date_error = parse_date(request.form.get("record_date"))
        error = error or date_error or day_error(rec_date, user)
        existing = None
        if not error:
            existing = query_one("SELECT * FROM lifestyle_records WHERE user_id = %s AND record_date = %s",
                                 (uid, rec_date))
            if mode == "add" and existing:
                # adding to a day that already exists: fill in the new boxes, keep the rest
                for key in LIFESTYLE_METRICS:
                    if values[key] is None:
                        values[key] = existing[key]
                notes = notes or existing["notes"]
            if all(v is None for v in values.values()) and not notes:
                error = ("Please enter at least one value." if mode == "add"
                         else "An entry needs at least one value. Use Delete to remove the whole day.")
            elif (values["sleep_hours"] is not None and values["exercise_minutes"] is not None
                  and to_dec(values["sleep_hours"]) * 60 + values["exercise_minutes"] > 1440):
                error = "Sleep and exercise together cannot be more than 24 hours for one day."
        if error and mode == "edit":
            editing = existing or {"record_date": rec_date}

        if not error:
            args = tuple(values[k] for k in LIFESTYLE_METRICS) + (notes,)
            if existing:
                sets = ", ".join(f"{k} = %s" for k in LIFESTYLE_METRICS)
                execute(f"UPDATE lifestyle_records SET {sets}, notes = %s WHERE lifestyle_id = %s",
                        args + (existing["lifestyle_id"],))
                verb = "updated"
            else:
                marks = ", ".join(["%s"] * (len(LIFESTYLE_METRICS) + 3))
                insert(f"""INSERT INTO lifestyle_records ({LIFESTYLE_COLUMNS}, notes, user_id, record_date)
                           VALUES ({marks})""", args + (uid, rec_date))
                verb = "saved"
            msg = f"Lifestyle entry for {nice_date(rec_date)} {verb}."
            if values["weight_kg"] is not None:
                newest = query_one("""SELECT MAX(record_date) AS d FROM lifestyle_records
                                      WHERE user_id = %s AND weight_kg IS NOT NULL""", (uid,))["d"]
                if newest == rec_date and to_dec(values["weight_kg"]) != to_dec(user["weight_kg"] or 0):
                    execute("UPDATE users SET weight_kg = %s WHERE user_id = %s", (values["weight_kg"], uid))
                    msg += " Your profile weight and BMI now use this weight."
            commit()
            flash(msg, "success")
            return redirect(url_for("lifestyle_page"))

    records = query(f"""SELECT lifestyle_id, record_date, {LIFESTYLE_COLUMNS}, notes
                        FROM lifestyle_records WHERE user_id = %s ORDER BY record_date DESC""", (uid,))
    page_rows, pager = paginate(records, request.args.get("page", 1, type=int))
    logged_today = bool(records) and records[0]["record_date"] == date.today()
    # columns for weight, waist, cigarettes and alcohol appear once something was logged in them
    extra = [k for k in LIFESTYLE_METRICS if k not in CORE_METRICS and any(r[k] is not None for r in records)]
    return render_template("lifestyle.html", records=page_rows, pager=pager, form=form, error=error,
                           editing=editing, week=lifestyle_summary(user, 7), extra=extra,
                           month=lifestyle_summary(user, 30), logged_today=logged_today)


@app.route("/lifestyle/<int:lifestyle_id>/delete", methods=["POST"])
@login_required
def delete_lifestyle(lifestyle_id):
    n = execute("DELETE FROM lifestyle_records WHERE lifestyle_id = %s AND user_id = %s",
                (lifestyle_id, g.user["user_id"]))
    commit()
    flash_done(n, "Entry deleted.", "That entry was not found. It may already have been deleted.")
    return redirect(back_to_same_page(url_for("lifestyle_page")))

# ====================================================================== guidance and alerts


@app.route("/guidance")
@login_required
def guidance_page():
    user = g.user
    latest = latest_per_test(user_records(user))
    items = sorted((r for r in latest if r["status"] in ("LOW", "HIGH")),
                   key=lambda r: r["test_date"], reverse=True)
    advice = {}
    if items:
        for a in query("SELECT test_id, status, food_advice, lifestyle_advice, doctor_note FROM guidance"):
            advice[(a["test_id"], a["status"].upper())] = a
    for r in items:
        r["g"] = advice.get((r["test_id"], r["status"]))
    no_range = [r for r in latest if r["status"] == "NO RANGE"]
    return render_template("guidance.html", items=items, total_tests=len(latest), no_range=no_range)


@app.route("/alerts")
@login_required
def alerts_page():
    show = request.args.get("show", "open")
    if show not in ("open", "resolved", "all"):
        show = "open"
    where = {"open": "AND a.is_resolved = FALSE", "resolved": "AND a.is_resolved = TRUE", "all": ""}[show]
    alerts = query(f"""SELECT a.alert_id, a.test_id, t.test_name, a.alert_type, a.severity, a.message,
                              a.created_at, a.is_resolved
                       FROM health_alerts a LEFT JOIN test_types t ON t.test_id = a.test_id
                       WHERE a.user_id = %s {where}
                       ORDER BY a.is_resolved ASC, a.created_at DESC, a.alert_id DESC""",
                   (g.user["user_id"],))
    page_rows, pager = paginate(alerts, request.args.get("page", 1, type=int))
    return render_template("alerts.html", alerts=page_rows, pager=pager, show=show)


@app.route("/alerts/<int:alert_id>/resolve", methods=["POST"])
@login_required
def resolve_alert(alert_id):
    n = execute("UPDATE health_alerts SET is_resolved = TRUE WHERE alert_id = %s AND user_id = %s AND is_resolved = FALSE",
                (alert_id, g.user["user_id"]))
    commit()
    if n:
        flash("Alert marked as resolved. It will come back if a new result for this test is LOW or HIGH.", "success")
    return redirect(back_to_same_page(url_for("alerts_page")))


@app.route("/alerts/resolve-all", methods=["POST"])
@login_required
def resolve_all_alerts():
    n = execute("UPDATE health_alerts SET is_resolved = TRUE WHERE user_id = %s AND is_resolved = FALSE",
                (g.user["user_id"],))
    commit()
    flash(f"{n} alert{'s' if n != 1 else ''} marked as resolved.", "success")
    return redirect(url_for("alerts_page"))

# ====================================================================== health record


def read_optional_date(f, field, label, user, allow_future=False):
    """An optional date from a form. Returns (date or None, error)."""
    text = (f.get(field) or "").strip()
    if not text:
        return None, None
    d, err = parse_date(text, label)
    err = err or day_error(d, user, label.lower(), allow_future)
    return (None, err) if err else (d, None)


RECORD_TABLES = {"condition": ("conditions", "condition_id"), "allergy": ("allergies", "allergy_id"),
                 "medicine": ("medications", "medication_id")}


@app.route("/record", methods=["GET", "POST"])
@login_required
def record_page():
    """Conditions, allergies, medicines and supplements."""
    user = g.user
    uid = user["user_id"]
    errors = {}
    f = request.form
    if request.method == "POST":
        action = f.get("action", "")
        item_id = f.get("id", type=int)

        if action == "add_condition":
            name = clean_text(f.get("name"), 100)
            since, err = read_optional_date(f, "diagnosed_on", "Diagnosis date", user)
            code, code_err = STD.clean_icd10(f.get("icd10_code"))
            err = err or (None if name else "Please type the condition's name.") or code_err
            if err:
                errors["condition"] = err
            else:
                code = code or STD.suggest_icd10(name)     # a name picked from the list brings its code
                insert("""INSERT INTO conditions (user_id, name, diagnosed_on, notes, icd10_code, is_sensitive)
                          VALUES (%s, %s, %s, %s, %s, %s)""",
                       (uid, enc(name), since, enc(clean_text(f.get("notes"), 255)), code, f.get("private") == "1"))
                commit()
                flash(f"{name} added to your conditions.", "success")
                return redirect(url_for("record_page") + "#conditions")

        elif action == "toggle_condition":
            n = execute("""UPDATE conditions SET is_active = CASE WHEN is_active THEN FALSE ELSE TRUE END
                           WHERE condition_id = %s AND user_id = %s""", (item_id, uid))
            commit()
            flash_done(n, "Condition updated.", "That condition was not found.")
            return redirect(url_for("record_page") + "#conditions")

        elif action == "add_allergy":
            substance = clean_text(f.get("substance"), 100)
            severity_ = f.get("severity", "MILD")
            err = ((None if substance else "Please type what you are allergic to.")
                   or (None if severity_ in ALLERGY_SEVERITIES else "Please choose how severe the reaction is."))
            if not err and query_one("SELECT allergy_id FROM allergies WHERE user_id = %s AND substance_key = %s",
                                     (uid, blind(substance))):
                err = f"{substance} is already in your allergies."
            if err:
                errors["allergy"] = err
            else:
                insert("""INSERT INTO allergies (user_id, substance, substance_key, reaction, severity)
                          VALUES (%s, %s, %s, %s, %s)""",
                       (uid, enc(substance), blind(substance), enc(clean_text(f.get("reaction"), 255)), severity_))
                commit()
                flash(f"Allergy to {substance} added.", "success")
                return redirect(url_for("record_page") + "#allergies")

        elif action == "add_medicine":
            name = clean_text(f.get("name"), 100)
            kind = f.get("kind", "MEDICINE")
            start, err = read_optional_date(f, "start_date", "Start date", user)
            end, err2 = read_optional_date(f, "end_date", "End date", user, allow_future=True)
            err = ((None if name else "Please type the medicine's name.")
                   or (None if kind in MED_KINDS else "Please choose medicine or supplement.")
                   or err or err2
                   or (None if not (start and end) or end >= start else "The end date must be on or after the start date."))
            if err:
                errors["medicine"] = err
            else:
                slots = ",".join(s for s in DOSE_SLOTS if s in f.getlist("dose_times"))
                insert("""INSERT INTO medications (user_id, name, dose, how_often, kind, reason, start_date, end_date,
                                                   dose_times, is_sensitive)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                       (uid, enc(name), enc(clean_text(f.get("dose"), 60)), enc(clean_text(f.get("how_often"), 60)),
                        kind, enc(clean_text(f.get("reason"), 100)), start, end, slots or None, f.get("private") == "1"))
                commit()
                flash(f"{name} added to your {'supplements' if kind == 'SUPPLEMENT' else 'medicines'}.", "success")
                return redirect(url_for("record_page") + "#medicines")

        elif action == "stop_medicine":
            med = query_one("SELECT name, start_date FROM medications WHERE medication_id = %s AND user_id = %s",
                            (item_id, uid))
            if med:
                stop = max(date.today(), med["start_date"] or date.today())
                execute("UPDATE medications SET end_date = %s WHERE medication_id = %s", (stop, item_id))
                commit()
                flash(f"{med['name']} marked as stopped on {nice_date(stop)}. It stays in your history.", "success")
            else:
                flash("That medicine was not found.", "error")
            return redirect(url_for("record_page") + "#medicines")

        elif action in ("private_condition", "private_medicine"):
            table, key = RECORD_TABLES[action[8:]]   # from the fixed dictionary, never from the form
            n = execute(f"""UPDATE {table} SET is_sensitive = CASE WHEN is_sensitive THEN FALSE ELSE TRUE END
                            WHERE {key} = %s AND user_id = %s""", (item_id, uid))
            commit()
            flash_done(n, "Updated: private records are shown to a hospital only when you say so.", "That item was not found.")
            return redirect(url_for("record_page"))

        elif action in ("delete_condition", "delete_allergy", "delete_medicine"):
            table, key = RECORD_TABLES[action[7:]]   # from the fixed dictionary, never from the form
            n = execute(f"DELETE FROM {table} WHERE {key} = %s AND user_id = %s", (item_id, uid))
            commit()
            flash_done(n, "Deleted.", "That item was not found. It may already have been deleted.")
            return redirect(url_for("record_page"))
        else:
            abort(400)

    conditions = by_text(query("""SELECT condition_id, name, diagnosed_on, is_active, notes, icd10_code, is_sensitive FROM conditions
                                  WHERE user_id = %s""", (uid,)), lambda c: not c["is_active"], "name")
    allergies = allergies_of(uid)
    meds = query("""SELECT medication_id, name, dose, how_often, kind, reason, start_date, end_date, dose_times, is_sensitive
                    FROM medications WHERE user_id = %s""", (uid,))
    for m in meds:
        m["current"] = m["end_date"] is None or m["end_date"] > date.today()
    meds = by_text(meds, lambda m: not m["current"], "kind", "name")
    return render_template("record.html", user=user, conditions=conditions, allergies=allergies, meds=meds, icd10=STD.ICD10,
                           dose_slots=DOSE_SLOTS,
                           errors=errors, form=f, severities=ALLERGY_SEVERITIES)

# ====================================================================== check-ups and heart risk


def valid_check_key(key):
    if key in CHECKS:
        return True
    m = key.startswith("retest-") and key[7:].isdigit() and int(key[7:]) in tests_by_id()
    return bool(m)


@app.route("/checkups", methods=["GET", "POST"])
@login_required
def checkups_page():
    user = g.user
    uid = user["user_id"]
    error, error_key = None, None
    if request.method == "POST":
        f = request.form
        action = f.get("action")
        if action == "done":
            key = f.get("check_key", "")
            done_on, error = read_optional_date(f, "done_on", "Date", user)
            nxt, err2 = read_optional_date(f, "next_due", "Next date", user, allow_future=True)
            error = ((None if valid_check_key(key) else "Unknown check-up.")
                     or error or (None if done_on else "Please enter the date it was done.") or err2
                     or (None if not nxt or nxt > done_on else "The next date must be after the date it was done."))
            if error:
                error_key = key
            else:
                notes = clean_text(f.get("notes"), 255)
                existing = query_one("""SELECT checkup_id FROM checkups_done
                                        WHERE user_id = %s AND check_key = %s AND done_on = %s""", (uid, key, done_on))
                if existing:
                    execute("UPDATE checkups_done SET next_due = %s, notes = %s WHERE checkup_id = %s",
                            (nxt, enc(notes), existing["checkup_id"]))
                else:
                    insert("""INSERT INTO checkups_done (user_id, check_key, done_on, next_due, notes)
                              VALUES (%s, %s, %s, %s, %s)""", (uid, key, done_on, nxt, enc(notes)))
                commit()
                flash(f"Marked as done on {nice_date(done_on)}.", "success")
                return redirect(url_for("checkups_page"))
        elif action == "undo":
            n = execute("DELETE FROM checkups_done WHERE checkup_id = %s AND user_id = %s",
                        (f.get("id", type=int), uid))
            commit()
            flash_done(n, "Removed.", "That entry was not found.")
            return redirect(url_for("checkups_page") + "#done")
        else:
            abort(400)

    latest = latest_per_test(user_records(user))
    conditions = active_conditions(uid)
    flags = condition_flags([c["name"] for c in conditions])
    meds = current_medications(uid)
    plan = checkups_for(user, latest, flags)
    names = {k: c["name"] for k, c in CHECKS.items()}
    names.update({f"retest-{t['test_id']}": f"Repeat {t['test_name']}" for t in all_tests()})
    done = query("""SELECT checkup_id, check_key, done_on, next_due, notes FROM checkups_done
                    WHERE user_id = %s ORDER BY done_on DESC LIMIT 50""", (uid,))
    for d in done:
        d["name"] = names.get(d["check_key"], d["check_key"])
    return render_template("checkups.html", plan=plan, risk=heart_risk_for(user, latest, flags, meds),
                           flags=flags, conditions=conditions, done=done, error=error, error_key=error_key,
                           age=calc_age(user["date_of_birth"], date.today()))

# ====================================================================== MediLocker
# medilocker.py imports helpers from this module. When the app is started with "python app.py"
# this module is called __main__, so it is also registered as "app" first, so there is only ever one app.
sys.modules.setdefault("app", sys.modules[__name__])
import medilocker  # noqa: E402

app.register_blueprint(medilocker.bp)
import family  # noqa: E402  version 5.0: family profiles and children's lockers
app.register_blueprint(family.bp)
import documents  # noqa: E402  version 5.0: the document vault
app.register_blueprint(documents.bp)
import sharing  # noqa: E402  version 5.0: read-only links for a doctor or carer
app.register_blueprint(sharing.bp)
import phone_import  # noqa: E402  version 5.0: phone health apps, medicine chart and doses
app.register_blueprint(phone_import.bp)

if __name__ == "__main__":
    app.run(debug=config.DEBUG)
