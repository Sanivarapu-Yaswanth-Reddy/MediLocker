"""MediLocker: a hospital opens a patient's record with the patient's approval.

Two kinds of people use these pages:
- patients (and their guardians), logged in as usual, on /locker
- hospital staff, logged in with their Hospital Code, on /hospital/...

The rules (see the MediLocker plan in the guide):
- nothing is opened without the patient's or a guardian's approval, in the app or with the emailed code,
  except break-glass, which shows only the emergency summary, needs two staff members and is reviewed;
- access covers only the sections asked for and ends by itself (or when the patient revokes it);
- every look at a patient's record is written to the access log, which the patient can read.

Registered on the app at the bottom of app.py.
"""
import hmac
from datetime import date, datetime, timedelta
from functools import wraps

import mysql.connector
from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import locker_logic as L
import mailer
import fhir_export
import privacy as P
import standards as STD
from app import (DUMMY_HASH, LOCK_MINUTES, MAX_FAILED_LOGINS, active_conditions, allergies_of, app, assign_locker_id,
                 auth_marker, by_text, check_second_step, current_medications, end_server_session, flash_done,
                 latest_per_test, lifestyle_summary, locked_message, login_required, new_server_session, nice_date,
                 note_rate, qr_svg, rate_limited, read_ticket, safe_next, second_step_row, server_session_ok,
                 start_ticket, this_page, two_step_action, two_step_page_data, user_records)
from db import commit, execute, insert, query, query_one
from fieldcrypt import enc
from logic import calc_age, check_password, check_username, clean_text, parse_date, sparkline

bp = Blueprint("ml", __name__)
STAFF_IDLE_MINUTES = 30


def now():
    return datetime.now().replace(microsecond=0)

# ====================================================================== shared helpers


def create_hospital(name, city, admin_username, admin_name, code=None, admin_password=None, hfr_id=None):
    """A verified hospital with its first ADMIN. Returns (hospital_id, code, admin password).
    Used by add_hospital.py (the operator) and seed_demo.py. Does not commit."""
    code = code or next(c for c in iter(L.new_hospital_code, None)
                        if not query_one("SELECT 1 AS x FROM hospitals WHERE hospital_code = %s", (c,)))
    hid = insert("INSERT INTO hospitals (hospital_code, name, city, hfr_id) VALUES (%s, %s, %s, %s)", (code, name, city, hfr_id))
    password = admin_password or L.new_temp_password()
    insert("""INSERT INTO staff (hospital_id, username, name, role, password_hash, must_change_password)
              VALUES (%s, %s, %s, 'ADMIN', %s, %s)""",
           (hid, admin_username, admin_name, generate_password_hash(password), admin_password is None))
    return hid, code, password


def patient_row(user_id):
    p = query_one("""SELECT user_id, name, date_of_birth, gender, height_cm, weight_kg, blood_group,
                            smoking_status, locker_id, email, email_verified, abha_number, abha_address
                     FROM users WHERE user_id = %s""", (user_id,))
    if p:
        p["gender"] = (p["gender"] or "").upper()
    return p


def load_request(request_id):
    return query_one("""SELECT r.*, h.name AS hospital_name, s.name AS staff_name, s.role AS staff_role,
                               c.name AS confirmer_name, c.role AS confirmer_role
                        FROM access_requests r
                        JOIN hospitals h ON h.hospital_id = r.hospital_id
                        JOIN staff s ON s.staff_id = r.staff_id
                        LEFT JOIN staff c ON c.staff_id = r.confirmed_by_staff_id
                        WHERE r.request_id = %s""", (request_id,))


def describe(r, t=None):
    """Adds state, labels and a plain sentence to a request row (for both sides)."""
    t = t or now()
    r["state"] = L.request_state(r, t)
    r["who"] = f"{L.staff_title(r['staff_name'], r['staff_role'])} ({L.ROLES[r['staff_role']]})"
    r["purpose_text"] = L.PURPOSES.get(r["purpose"], r["purpose"])
    r["sections_text"] = L.sections_text(r["scopes"])
    r["duration_text"] = L.DURATIONS.get(r["hours"], f"{r['hours']} hours")
    r["minutes_left"] = (max(0, int((r["created_at"] + timedelta(minutes=L.PENDING_MINUTES) - t).total_seconds() // 60))
                         if r["state"] == "pending" else None)
    return r


def approve(r, user_id, via, private=False):
    """private=True: the patient also shows records they marked private (only possible in the app)."""
    t = now()
    scopes = r["scopes"] + ("," + L.PRIVATE_SCOPE if private and L.PRIVATE_SCOPE not in r["scopes"].split(",") else "")
    execute("""UPDATE access_requests SET status = 'APPROVED', decided_by_user_id = %s, decided_via = %s,
                      decided_at = %s, expires_at = %s, code_hash = NULL, scopes = %s
               WHERE request_id = %s AND status = 'PENDING'""",
            (user_id, via, t, t + timedelta(hours=r["hours"]), scopes, r["request_id"]))


def ward_ids(user_id):
    """The people this user is an active guardian for."""
    return [r["patient_id"] for r in query("""SELECT patient_id FROM guardian_links
                                              WHERE guardian_user_id = %s AND status = 'ACTIVE'""", (user_id,))]


def can_decide(user_id, r):
    return r["patient_id"] == user_id or r["patient_id"] in ward_ids(user_id)


def in_list(ids):
    """'%s, %s' placeholders for an IN (...) of known integer ids."""
    return ", ".join(["%s"] * len(ids))


@bp.app_context_processor
def medilocker_banners():
    """Banners on every patient page: requests waiting for an answer, and recent emergency access."""
    user = g.get("user")
    if not user or "staff_id" in session:
        return {}
    try:
        ids = [user["user_id"]] + ward_ids(user["user_id"])
        rows = query(f"""SELECT r.request_id, r.status, r.kind, r.created_at, r.expires_at, h.name AS hospital_name,
                                u.name AS patient_name, r.patient_id
                         FROM access_requests r JOIN hospitals h ON h.hospital_id = r.hospital_id
                         JOIN users u ON u.user_id = r.patient_id
                         WHERE r.patient_id IN ({in_list(ids)})
                           AND (r.status = 'PENDING' OR (r.kind = 'EMERGENCY' AND r.created_at >= %s))""",
                     tuple(ids) + (now() - timedelta(hours=48),))
    except mysql.connector.Error:
        return {}
    t = now()
    pending = [r for r in rows if r["status"] == "PENDING" and L.request_state(r, t) == "pending"]
    emergencies = [r for r in rows if r["kind"] == "EMERGENCY"]
    return {"ml_pending": pending, "ml_emergencies": emergencies}

# ====================================================================== patient side: /locker


@bp.route("/locker", methods=["GET", "POST"])
@login_required
def locker():
    user = g.user
    uid = user["user_id"]
    if not user["locker_id"]:
        user["locker_id"] = assign_locker_id(uid)
        commit()
    errors = {}
    f = request.form
    if request.method == "POST":
        action = f.get("action", "")
        rid = f.get("id", type=int)
        actor = g.owner["user_id"]       # a parent deciding for their child is recorded as the parent (5.0)

        if action == "abha":
            abha, err = L.clean_abha(f.get("abha"))
            address, err2 = STD.clean_abha_address(f.get("abha_address"))
            if err or err2:
                errors["abha"] = err or err2
            else:
                execute("UPDATE users SET abha_number = %s, abha_address = %s WHERE user_id = %s", (enc(abha), enc(address), uid))
                commit()
                flash("ABHA details saved. They will be checked when MediLocker connects to ABDM." if (abha or address)
                      else "ABHA details removed.", "success")
                return redirect(url_for("ml.locker") + "#ids")

        elif action in ("approve", "deny", "revoke"):
            r = load_request(rid) if rid else None
            if not r or not can_decide(uid, r):
                flash("That request was not found.", "error")
                return redirect(url_for("ml.locker"))
            describe(r)
            if action == "revoke":
                if r["state"] not in ("active", "pending"):
                    flash("That access had already ended.", "info")
                else:
                    execute("""UPDATE access_requests SET status = 'REVOKED', expires_at = %s,
                                      decided_by_user_id = COALESCE(decided_by_user_id, %s), decided_at = COALESCE(decided_at, %s)
                               WHERE request_id = %s""", (now(), actor, now(), rid))
                    commit()
                    flash(f"Access by {r['hospital_name']} ended now.", "success")
            elif r["state"] != "pending":
                flash("That request is no longer waiting for an answer (it was answered or has expired).", "info")
            elif action == "approve":
                approve(r, actor, "APP", private=f.get("private") == "1")
                commit()
                flash(f"Approved: {r['hospital_name']} can see the {r['sections_text']} for {r['duration_text']}. "
                      "You can end it at any time below.", "success")
            else:
                execute("""UPDATE access_requests SET status = 'DENIED', decided_by_user_id = %s, decided_via = 'APP',
                                  decided_at = %s, code_hash = NULL WHERE request_id = %s""", (actor, now(), rid))
                commit()
                flash(f"Refused. {r['hospital_name']} cannot see the record.", "success")
            return redirect(url_for("ml.locker"))

        elif action == "invite":
            digits, err = L.clean_locker(f.get("locker"))
            relationship = f.get("relationship", "")
            other = query_one("SELECT user_id, name FROM users WHERE locker_id = %s", (digits,)) if digits else None
            if not err and relationship not in L.RELATIONSHIPS:
                err = "Please choose how this person is related to you."
            if not err and not other:
                err = "No MediLocker has this number. Ask your guardian for the number on their MediLocker page."
            if not err and other["user_id"] == uid:
                err = "That is your own number."
            if not err and query_one("""SELECT 1 AS x FROM guardian_links WHERE patient_id = %s AND guardian_user_id = %s""",
                                     (uid, other["user_id"])):
                err = f"{other['name']} is already on your list."
            if not err and query_one("SELECT COUNT(*) AS n FROM guardian_links WHERE patient_id = %s", (uid,))["n"] >= L.MAX_GUARDIANS:
                err = f"You can have up to {L.MAX_GUARDIANS} guardians."
            if err:
                errors["invite"] = err
            else:
                insert("""INSERT INTO guardian_links (patient_id, guardian_user_id, relationship, created_at)
                          VALUES (%s, %s, %s, %s)""", (uid, other["user_id"], relationship, now()))
                commit()
                flash(f"Invitation sent. {other['name']} becomes your guardian after accepting it on their MediLocker page.", "success")
                return redirect(url_for("ml.locker") + "#guardians")

        elif action in ("accept_link", "end_link"):
            link = query_one("SELECT * FROM guardian_links WHERE link_id = %s AND (patient_id = %s OR guardian_user_id = %s)",
                             (rid, uid, uid))
            if not link:
                flash("That invitation was not found.", "error")
            elif action == "accept_link":
                if link["guardian_user_id"] != uid or link["status"] != "PENDING":
                    flash("Only the invited person can accept.", "error")
                else:
                    execute("UPDATE guardian_links SET status = 'ACTIVE' WHERE link_id = %s", (rid,))
                    commit()
                    flash("You are now a guardian. You can answer hospital requests for this person.", "success")
            else:
                execute("UPDATE users SET nominee_link_id = NULL WHERE nominee_link_id = %s", (rid,))
                execute("DELETE FROM guardian_links WHERE link_id = %s", (rid,))
                commit()
                flash("Guardian link ended.", "success")
            return redirect(url_for("ml.locker") + "#guardians")
        else:
            abort(400)

    t = now()
    wards = ward_ids(uid)
    ids = [uid] + wards
    reqs = [describe(r, t) for r in query(f"""
        SELECT r.*, h.name AS hospital_name, s.name AS staff_name, s.role AS staff_role,
               c.name AS confirmer_name, c.role AS confirmer_role, u.name AS patient_name, d.name AS decided_by_name
        FROM access_requests r JOIN hospitals h ON h.hospital_id = r.hospital_id
        JOIN staff s ON s.staff_id = r.staff_id LEFT JOIN staff c ON c.staff_id = r.confirmed_by_staff_id
        JOIN users u ON u.user_id = r.patient_id LEFT JOIN users d ON d.user_id = r.decided_by_user_id
        WHERE r.patient_id IN ({in_list(ids)})
        ORDER BY r.created_at DESC, r.request_id DESC LIMIT 60""", tuple(ids))]
    views = {}
    if reqs:
        rids = [r["request_id"] for r in reqs]
        for v in query(f"""SELECT a.request_id, a.section, a.at, s.name AS staff_name, s.role AS staff_role
                           FROM access_log a JOIN staff s ON s.staff_id = a.staff_id
                           WHERE a.request_id IN ({in_list(rids)}) ORDER BY a.at""", tuple(rids)):
            v["who"] = L.staff_title(v["staff_name"], v["staff_role"])
            v["what"] = {"write:visit": "added a visit record", "write:history": "wrote down reported history",
                         "verify": "verified reported history", "export:fhir": "downloaded the approved parts (FHIR file)",
                         "document": "downloaded a document", "share": "opened"}.get(v["section"], "viewed the " + L.SHORT_SECTIONS.get(v["section"], v["section"]))
            views.setdefault(v["request_id"], []).append(v)
    for r in reqs:
        r["views"] = views.get(r["request_id"], [])
        r["for_me"] = r["patient_id"] == uid

    visits = query("""SELECT v.*, h.name AS hospital_name, s.name AS staff_name, s.role AS staff_role
                      FROM visit_records v JOIN hospitals h ON h.hospital_id = v.hospital_id JOIN staff s ON s.staff_id = v.staff_id
                      WHERE v.patient_id = %s ORDER BY v.visit_date DESC, v.visit_id DESC""", (uid,))
    for v in visits:
        v["sealed"] = L.seal_ok(v, app.secret_key)
        v["by"] = L.staff_title(v["staff_name"], v["staff_role"])
    reported = query("""SELECT e.*, h.name AS hospital_name, s.name AS staff_name, vs.name AS verifier_name
                        FROM reported_history e JOIN hospitals h ON h.hospital_id = e.hospital_id
                        JOIN staff s ON s.staff_id = e.staff_id LEFT JOIN staff vs ON vs.staff_id = e.verified_by_staff_id
                        WHERE e.patient_id = %s ORDER BY e.created_at DESC""", (uid,))
    guardians = query("""SELECT l.link_id, l.relationship, l.status, l.created_at, u.name, u.locker_id
                         FROM guardian_links l JOIN users u ON u.user_id = l.guardian_user_id
                         WHERE l.patient_id = %s ORDER BY l.status, u.name""", (uid,))
    caring = query("""SELECT l.link_id, l.relationship, l.status, l.created_at, u.name
                      FROM guardian_links l JOIN users u ON u.user_id = l.patient_id
                      WHERE l.guardian_user_id = %s ORDER BY l.status, u.name""", (uid,))
    return render_template(
        "locker/locker.html", user=user, errors=errors, form=f,
        locker=L.format_locker(user["locker_id"]), abha=L.format_abha(user["abha_number"]),
        qr=qr_svg(url_for("ml.staff_find", locker=user["locker_id"], _external=True)),
        pending=[r for r in reqs if r["state"] == "pending"], active=[r for r in reqs if r["state"] == "active"],
        history=[r for r in reqs if r["state"] not in ("pending",)], visits=visits, reported=reported,
        guardians=guardians, caring=caring, relationships=L.RELATIONSHIPS, categories=L.HISTORY_CATEGORIES,
        roles=L.ROLES, pending_minutes=L.PENDING_MINUTES)


@bp.route("/locker/card")
@login_required
def locker_card():
    user = g.user
    if not user["locker_id"]:
        user["locker_id"] = assign_locker_id(user["user_id"])
        commit()
    emergency = request.args.get("emergency") == "1"
    allergies = allergies_of(user["user_id"], "substance, severity", worst_first=True) if emergency else []
    return render_template("locker/card.html", user=user, emergency=emergency, allergies=allergies,
                           locker=L.format_locker(user["locker_id"]),
                           qr=qr_svg(url_for("ml.staff_find", locker=user["locker_id"], _external=True), scale=5))

# ====================================================================== staff sign-in


def staff_required(*roles):
    """Hospital staff pages. With roles, only those roles may open the page."""
    def deco(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            sid = session.get("staff_id")
            nxt = this_page()
            if sid is None:
                return redirect(url_for("ml.staff_login", next=nxt))
            t = datetime.now().timestamp()
            if t - session.get("staff_seen", t) > STAFF_IDLE_MINUTES * 60:
                end_server_session()
                session.clear()
                flash(f"Logged out after {STAFF_IDLE_MINUTES} minutes without activity. Please log in again.", "info")
                return redirect(url_for("ml.staff_login", next=nxt))
            session["staff_seen"] = t
            s = query_one("""SELECT s.staff_id, s.hospital_id, s.username, s.name, s.role, s.registration_no,
                                    s.password_hash, s.must_change_password, s.is_active, s.totp_secret,
                                    h.name AS hospital_name, h.hospital_code, h.city, h.is_active AS hospital_active
                             FROM staff s JOIN hospitals h ON h.hospital_id = s.hospital_id WHERE s.staff_id = %s""", (sid,))
            if (s is None or not s["is_active"] or not s["hospital_active"]
                    or session.get("staff_auth") != auth_marker(s["password_hash"]) or not server_session_ok("staff", sid)):
                session.clear()
                flash("Please log in again.", "info")
                return redirect(url_for("ml.staff_login"))
            s["title"] = L.staff_title(s["name"], s["role"])
            s["role_label"] = L.ROLES[s["role"]]
            g.staff = s
            if s["must_change_password"] and request.endpoint not in ("ml.staff_password", "ml.staff_logout"):
                return redirect(url_for("ml.staff_password"))
            # version 4.1: two-step sign-in is required for every staff account
            if not s["totp_secret"] and request.endpoint not in ("ml.staff_two_step", "ml.staff_logout", "ml.staff_password"):
                flash("Set up two-step sign-in before you continue: hospital accounts need it.", "info")
                return redirect(url_for("ml.staff_two_step"))
            # version 4.1: the hospital's admin must accept the current MediLocker hospital terms first
            if request.endpoint not in TERMS_EXEMPT and not terms_accepted(s["hospital_id"]):
                return redirect(url_for("ml.staff_terms"))
            if roles and s["role"] not in roles:
                abort(403, f"This page is for: {', '.join(L.ROLES[r] for r in roles)}.")
            return view(*args, **kwargs)
        return wrapped
    return deco


TERMS_EXEMPT = {"ml.staff_terms", "ml.staff_logout", "ml.staff_password", "ml.staff_two_step"}


def terms_accepted(hospital_id):
    return bool(query_one("SELECT 1 AS x FROM hospital_terms WHERE hospital_id = %s AND terms_version >= %s",
                          (hospital_id, P.TERMS_VERSION)))


def record_failed_staff(s):
    fails = (s["failed_logins"] or 0) + 1
    locked_until = None
    if fails >= MAX_FAILED_LOGINS:
        locked_until = datetime.now() + timedelta(minutes=LOCK_MINUTES)
        fails = 0
    execute("UPDATE staff SET failed_logins = %s, locked_until = %s WHERE staff_id = %s", (fails, locked_until, s["staff_id"]))
    commit()


@bp.route("/hospital/login", methods=["GET", "POST"])
def staff_login():
    if "staff_id" in session:
        return redirect(url_for("ml.staff_home"))
    error, code, username = None, "", ""
    next_url = safe_next(request.args.get("next"))
    if request.method == "POST":
        f = request.form
        code = L.clean_code(f.get("hospital_code"))
        username = f.get("username", "").strip()
        password = f.get("password", "")
        hosp = query_one("SELECT hospital_id FROM hospitals WHERE hospital_code = %s AND is_active = TRUE", (code,)) if code else None
        s = query_one("""SELECT staff_id, name, password_hash, failed_logins, locked_until, is_active, totp_secret FROM staff
                         WHERE hospital_id = %s AND username = %s""", (hosp["hospital_id"], username)) if hosp and username else None
        error = rate_limited("staff_login") or locked_message(s)
        if not error:
            if s and s["is_active"] and check_password_hash(s["password_hash"], password):
                if s["totp_secret"]:
                    start_ticket("staff_2fa", s["staff_id"], s["password_hash"], next_url)
                    return redirect(url_for("ml.staff_login_code"))
                execute("UPDATE staff SET failed_logins = 0, locked_until = NULL WHERE staff_id = %s", (s["staff_id"],))
                commit()
                return finish_staff_login(s, next_url)     # no second step yet: staff_required sends them to set it up
            if s:
                record_failed_staff(s)
            else:
                check_password_hash(DUMMY_HASH, password)     # same delay as a real check
            note_rate("staff_login")
            error = "The Hospital Code, username or password is not correct."
    return render_template("hospital/login.html", error=error, code=code, username=username, next_url=next_url)


def finish_staff_login(s, next_url=None):
    end_server_session()
    session.clear()       # a staff login never shares a browser session with a patient login
    session["staff_id"] = s["staff_id"]
    session["staff_auth"] = auth_marker(s["password_hash"])
    session["staff_seen"] = datetime.now().timestamp()
    session["sid"] = new_server_session("staff", s["staff_id"])
    return redirect(next_url or url_for("ml.staff_home"))


@bp.route("/hospital/login/code", methods=["GET", "POST"])
def staff_login_code():
    row, ticket = read_ticket("staff_2fa", "staff")
    if row is None:
        flash("Please log in again: the sign-in took too long.", "info")
        return redirect(url_for("ml.staff_login"))
    error = locked_message(row) or (rate_limited("code") if request.method == "POST" else None)
    if request.method == "POST" and not error:
        how = check_second_step("staff", row, request.form.get("code"))
        if how:
            execute("UPDATE staff SET failed_logins = 0, locked_until = NULL WHERE staff_id = %s", (row["staff_id"],))
            commit()
            if how == "backup":
                flash("Backup code used. Make new ones on your Two-step sign-in page.", "info")
            return finish_staff_login(row, ticket.get("next"))
        record_failed_staff(row)
        note_rate("code")
        error = (locked_message(query_one("SELECT locked_until FROM staff WHERE staff_id = %s", (row["staff_id"],)))
                 or "That code is not right. Type the newest code from your authenticator app, or a backup code.")
    return render_template("login_code.html", error=error, message=None, can_email=False,
                           action=url_for("ml.staff_login_code"), cancel=url_for("ml.staff_login"),
                           base="hospital/hospital_base.html")


@bp.route("/hospital/two-step", methods=["GET", "POST"])
@staff_required()
def staff_two_step():
    s = g.staff
    row = second_step_row("staff", s["staff_id"])
    error = message = codes = None
    if request.method == "POST":
        error, message, codes = two_step_action("staff", row, request.form, can_turn_off=False)
        commit()
        if not error and not codes:
            if message:
                flash(message, "success")
            return redirect(url_for("ml.staff_two_step"))
        row = second_step_row("staff", s["staff_id"])
    return render_template("two_step.html", base="hospital/hospital_base.html", error=error, message=message,
                           codes=codes, can_turn_off=False, action=url_for("ml.staff_two_step"), staff=True,
                           **two_step_page_data(row, f"{s['hospital_code']}/{s['username']}"))


@bp.route("/hospital/terms", methods=["GET", "POST"])
@staff_required()
def staff_terms():
    """The MediLocker hospital terms. The hospital admin accepts them once (again when they change);
    until then no one at the hospital can find patients."""
    s = g.staff
    accepted = query_one("""SELECT t.accepted_at, st.name FROM hospital_terms t JOIN staff st ON st.staff_id = t.staff_id
                            WHERE t.hospital_id = %s AND t.terms_version >= %s ORDER BY t.accepted_at DESC LIMIT 1""",
                         (s["hospital_id"], P.TERMS_VERSION))
    error = None
    if request.method == "POST":
        if s["role"] != "ADMIN":
            abort(403, "Only your hospital's admin can accept the terms.")
        if request.form.get("accept") != "yes":
            error = "Tick the box to accept the terms for your hospital."
        elif not accepted:
            insert("INSERT INTO hospital_terms (hospital_id, staff_id, terms_version, accepted_at) VALUES (%s, %s, %s, %s)",
                   (s["hospital_id"], s["staff_id"], P.TERMS_VERSION, now()))
            commit()
            flash("Terms accepted for your hospital. Your staff can now use MediLocker.", "success")
            return redirect(url_for("ml.staff_home"))
    return render_template("hospital/terms.html", accepted=accepted, error=error, P=P,
                           contact_email=mailer.setting("GRIEVANCE_EMAIL", ""))


@bp.route("/hospital/logout", methods=["POST"])
def staff_logout():
    end_server_session()
    session.clear()
    flash("You have been logged out of the hospital portal.", "info")
    return redirect(url_for("ml.staff_login"))


@bp.route("/hospital/password", methods=["GET", "POST"])
@staff_required()
def staff_password():
    s = g.staff
    error = None
    if request.method == "POST":
        f = request.form
        new = f.get("new_password", "")
        error = ((None if check_password_hash(s["password_hash"], f.get("current_password", "")) else "Your current password is not correct.")
                 or check_password(new, s["username"])
                 or (None if new == f.get("confirm_password", "") else "The two new passwords do not match.")
                 or (None if not check_password_hash(s["password_hash"], new) else "Choose a password different from the current one."))
        if not error:
            h = generate_password_hash(new)
            execute("UPDATE staff SET password_hash = %s, must_change_password = FALSE WHERE staff_id = %s", (h, s["staff_id"]))
            commit()
            session["staff_auth"] = auth_marker(h)
            flash("Password changed.", "success")
            return redirect(url_for("ml.staff_home"))
    return render_template("hospital/password.html", error=error, must=s["must_change_password"])

# ====================================================================== staff: home, find, request


@bp.route("/hospital")
@staff_required()
def staff_home():
    s = g.staff
    t = now()
    reqs = [describe(r, t) for r in query("""
        SELECT r.*, h.name AS hospital_name, st.name AS staff_name, st.role AS staff_role, u.name AS patient_name, u.locker_id
        FROM access_requests r JOIN hospitals h ON h.hospital_id = r.hospital_id
        JOIN staff st ON st.staff_id = r.staff_id JOIN users u ON u.user_id = r.patient_id
        WHERE r.hospital_id = %s ORDER BY r.created_at DESC LIMIT 40""", (s["hospital_id"],))]
    for r in reqs:
        r["masked"] = L.mask_name(r["patient_name"])
        r["locker_end"] = (r["locker_id"] or "")[-4:]
    unreviewed = query_one("""SELECT COUNT(*) AS n FROM access_requests
                              WHERE hospital_id = %s AND kind = 'EMERGENCY' AND reviewed_at IS NULL""", (s["hospital_id"],))["n"]
    return render_template("hospital/home.html", reqs=reqs, active=[r for r in reqs if r["state"] == "active"],
                           unreviewed=unreviewed, can_view=s["role"] in L.VIEW_ROLES,
                           can_emergency=s["role"] in L.EMERGENCY_ROLES)


def lookup_blocked(staff_id):
    since = now() - timedelta(minutes=L.LOOKUP_WINDOW_MINUTES)
    misses = query_one("""SELECT COUNT(*) AS n FROM lookup_attempts WHERE staff_id = %s AND at >= %s AND found = FALSE""",
                       (staff_id, since))["n"]
    if not L.lookups_blocked(misses):
        return None
    return (f"Too many numbers that were not found in the last {L.LOOKUP_WINDOW_MINUTES} minutes. "
            f"Lookups are paused for {L.LOOKUP_BLOCK_MINUTES} minutes; this protects patients from number guessing.")


def find_patient(text, staff_id):
    """(patient row or None, error). Counts a valid-looking number that is not found towards the throttle."""
    digits, err = L.clean_locker(text)
    if err:
        return None, err
    err = lookup_blocked(staff_id)
    if err:
        return None, err
    p = query_one("SELECT user_id FROM users WHERE locker_id = %s AND locker_enabled = TRUE", (digits,))  # off = not findable
    insert("INSERT INTO lookup_attempts (staff_id, at, found) VALUES (%s, %s, %s)", (staff_id, now(), bool(p)))
    commit()
    if not p:
        return None, "No MediLocker has this number. Ask the patient to check it on their MediLocker page or card."
    return patient_row(p["user_id"]), None


@bp.route("/hospital/find", methods=["GET", "POST"])
@staff_required()
def staff_find():
    s = g.staff
    error, patient = None, None
    locker_text = request.values.get("locker", "")
    if request.method == "POST":
        patient, error = find_patient(locker_text, s["staff_id"])
    preview = None
    if patient:
        preview = {"masked": L.mask_name(patient["name"]), "sex": patient["gender"].capitalize(),
                   "age": calc_age(patient["date_of_birth"], date.today()), "locker": L.format_locker(patient["locker_id"]),
                   "email": bool(patient["email"] and patient["email_verified"]),
                   "guardians": query_one("SELECT COUNT(*) AS n FROM guardian_links WHERE patient_id = %s AND status = 'ACTIVE'",
                                          (patient["user_id"],))["n"]}
    return render_template("hospital/find.html", error=error, preview=preview,
                           locker_text=L.format_locker(patient["locker_id"]) if patient else locker_text,
                           purposes=L.PURPOSES, sections=L.SECTIONS, durations=L.DURATIONS,
                           can_emergency=s["role"] in L.EMERGENCY_ROLES)


@bp.route("/hospital/request", methods=["POST"])
@staff_required()
def staff_request():
    s = g.staff
    f = request.form
    digits, err = L.clean_locker(f.get("locker"))
    patient = None
    if not err:
        p = query_one("SELECT user_id FROM users WHERE locker_id = %s AND locker_enabled = TRUE", (digits,))  # off = not findable
        patient = patient_row(p["user_id"]) if p else None
        err = None if patient else "No MediLocker has this number."
    purpose = f.get("purpose", "")
    hours = f.get("hours", type=int)
    err = (err or (None if purpose in L.PURPOSES else "Please choose the purpose.")
           or (None if hours in L.DURATIONS else "Please choose for how long."))
    recent = query_one("SELECT COUNT(*) AS n FROM access_requests WHERE staff_id = %s AND created_at >= %s",
                       (s["staff_id"], now() - timedelta(hours=1)))["n"]
    if not err and recent >= L.REQUESTS_PER_HOUR:
        err = f"You have sent {L.REQUESTS_PER_HOUR} requests in the last hour. Please wait a little."
    if err:
        flash(err, "error")
        return redirect(url_for("ml.staff_find", locker=f.get("locker", "")))
    sections = L.parse_sections(f.getlist("sections"))
    code = L.new_otp()
    t = now()
    rid = insert("""INSERT INTO access_requests (patient_id, hospital_id, staff_id, purpose, purpose_note, scopes, hours, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                 (patient["user_id"], s["hospital_id"], s["staff_id"], purpose, enc(clean_text(f.get("purpose_note"), 255)),
                  ",".join(sections), hours, t))
    execute("UPDATE access_requests SET code_hash = %s WHERE request_id = %s", (L.otp_hash(code, app.secret_key, rid), rid))
    commit()
    note = "The request is waiting for the patient's answer."
    if patient["email"] and patient["email_verified"]:
        subject, body = L.code_email(patient["name"].split(" ")[0], s["hospital_name"], L.PURPOSES[purpose],
                                     L.sections_text(",".join(sections)), L.DURATIONS[hours], code)
        try:
            status, _ = mailer.send(patient["email"], subject, body)
            note += " A 6-digit code was emailed to the patient" + (" (saved in the outbox: no mail server is set up)." if status == "saved" else ".")
        except OSError:
            app.logger.exception("Could not email the MediLocker code")
            note += " The code email could not be sent: the patient (or a guardian) can approve in the app."
    else:
        note += " The patient has no confirmed email, so they (or a guardian) approve in the app."
    flash(note, "success")
    return redirect(url_for("ml.staff_request_status", request_id=rid))


def hospital_request(request_id):
    """A request of the logged-in staff member's own hospital, or 404."""
    r = load_request(request_id)
    if r is None or r["hospital_id"] != g.staff["hospital_id"]:
        abort(404)
    describe(r)
    p = query_one("SELECT name, locker_id FROM users WHERE user_id = %s", (r["patient_id"],))
    r["masked"] = L.mask_name(p["name"])
    r["locker"] = L.format_locker(p["locker_id"])
    return r


def consent_json(request_id):
    """An ABDM-style consent artefact for a MediLocker request (version 4.2)."""
    import json
    from flask import Response
    r = load_request(request_id)
    patient = query_one("SELECT locker_id, abha_address FROM users WHERE user_id = %s", (r["patient_id"],))
    hospital = query_one("SELECT name, hospital_code, hfr_id FROM hospitals WHERE hospital_id = %s", (r["hospital_id"],))
    staff = query_one("SELECT name, registration_no, hpr_id FROM staff WHERE staff_id = %s", (r["staff_id"],))
    art = STD.consent_artefact(r, patient, hospital, staff, L.parse_sections(r["scopes"].split(",")))
    return Response(json.dumps(art, indent=2, ensure_ascii=False), mimetype="application/json")


@bp.route("/locker/requests/<int:request_id>/consent.json")
@login_required
def locker_consent(request_id):
    r = load_request(request_id)
    if not r or not can_decide(g.user["user_id"], r):
        abort(404)
    return consent_json(request_id)


@bp.route("/hospital/requests/<int:request_id>/consent.json")
@staff_required()
def staff_request_consent(request_id):
    hospital_request(request_id)          # 404 for another hospital's request
    return consent_json(request_id)


@bp.route("/hospital/requests/<int:request_id>")
@staff_required()
def staff_request_status(request_id):
    r = hospital_request(request_id)
    return render_template("hospital/request.html", r=r, tries_left=L.CODE_TRIES - r["code_tries"],
                           can_view=g.staff["role"] in L.VIEW_ROLES)


@bp.route("/hospital/requests/<int:request_id>/code", methods=["POST"])
@staff_required()
def staff_request_code(request_id):
    r = hospital_request(request_id)
    if r["state"] != "pending":
        flash("This request is no longer waiting for a code.", "info")
        return redirect(url_for("ml.staff_request_status", request_id=request_id))
    code = "".join(ch for ch in request.form.get("code", "") if ch.isdigit())[:6]
    if len(code) == 6 and r["code_hash"] and hmac.compare_digest(L.otp_hash(code, app.secret_key, request_id), r["code_hash"]):
        approve(r, r["patient_id"], "CODE")
        commit()
        flash("Code accepted: access is open.", "success")
    else:
        tries = r["code_tries"] + 1
        if tries >= L.CODE_TRIES:
            execute("UPDATE access_requests SET code_tries = %s, status = 'BLOCKED', code_hash = NULL WHERE request_id = %s",
                    (tries, request_id))
            flash("Wrong code too many times: this request is blocked. Make a new request if the patient agrees.", "error")
        else:
            execute("UPDATE access_requests SET code_tries = %s WHERE request_id = %s", (tries, request_id))
            flash(f"That code is not right. {L.CODE_TRIES - tries} tr{'y' if L.CODE_TRIES - tries == 1 else 'ies'} left.", "error")
        commit()
    return redirect(url_for("ml.staff_request_status", request_id=request_id))

# ====================================================================== staff: the patient's record


def log_view(r, section):
    insert("""INSERT INTO access_log (request_id, staff_id, patient_id, hospital_id, section, at)
              VALUES (%s, %s, %s, %s, %s, %s)""",
           (r["request_id"], g.staff["staff_id"], r["patient_id"], r["hospital_id"], section, now()))


def active_request(request_id):
    """An open access of this hospital, or a redirect to its status page."""
    r = hospital_request(request_id)
    if r["state"] != "active":
        flash("This access is not open (it has not been approved, it has ended, or the patient ended it).", "error")
        return None, redirect(url_for("ml.staff_request_status", request_id=request_id))
    return r, None


def section_data(patient, section, private=False):
    """What a hospital sees in one section. private=True only when the patient allowed their private records."""
    uid = patient["user_id"]
    if section == "summary":
        return {
            "allergies": allergies_of(uid, "substance, reaction, severity", worst_first=True),
            "conditions": active_conditions(uid, private),
            "meds": current_medications(uid, private),
            "contacts": query("""SELECT u.name, l.relationship, CASE WHEN u.email_verified THEN u.email END AS email
                                 FROM guardian_links l JOIN users u ON u.user_id = l.guardian_user_id
                                 WHERE l.patient_id = %s AND l.status = 'ACTIVE' ORDER BY u.name""", (uid,)),
        }
    if section == "labs":
        rows = user_records(patient)
        latest = latest_per_test(rows)
        groups = {}
        for r in sorted(latest, key=lambda r: (r["category_id"], r["test_id"])):
            groups.setdefault(r["category_name"], []).append(r)
        history = {}
        for r in rows:                         # newest first
            history.setdefault(r["test_id"], []).append(r["val"])
        trends = {tid: sparkline(list(reversed(v[:8]))) for tid, v in history.items()}   # version 5.0
        return {"groups": groups, "abnormal": [r for r in latest if r["status"] in ("LOW", "HIGH")], "total": len(rows),
                "trends": trends, "counts": {tid: min(len(v), 8) for tid, v in history.items()}}
    if section == "history":
        return {"conditions": by_text(query("""SELECT name, diagnosed_on, is_active, notes, icd10_code FROM conditions
                                               WHERE user_id = %s AND (is_sensitive = FALSE OR %s)""", (uid, private)),
                                      lambda c: not c["is_active"], "name"),
                "meds": query("""SELECT name, dose, how_often, kind, reason, start_date, end_date FROM medications
                                 WHERE user_id = %s AND (is_sensitive = FALSE OR %s) ORDER BY start_date DESC""", (uid, private))}
    if section == "lifestyle":
        return {"month": lifestyle_summary(patient, 30)}
    if section == "documents":
        import documents as D
        return {"docs": D.documents_of(uid, private), "categories": D.CATEGORIES}
    if section == "visits":
        visits = query("""SELECT v.*, h.name AS hospital_name, s.name AS staff_name, s.role AS staff_role
                          FROM visit_records v JOIN hospitals h ON h.hospital_id = v.hospital_id JOIN staff s ON s.staff_id = v.staff_id
                          WHERE v.patient_id = %s ORDER BY v.visit_date DESC, v.visit_id DESC""", (uid,))
        for v in visits:
            v["sealed"] = L.seal_ok(v, app.secret_key)
            v["by"] = L.staff_title(v["staff_name"], v["staff_role"])
        return {"visits": visits}
    return {}


def fhir_bundle_for(patient, sections=None):
    """A FHIR R4 Bundle of a person's record. sections=None: everything (for the person themselves);
    otherwise only what those MediLocker sections show (for a hospital)."""
    uid = patient["user_id"]
    every = sections is None
    private = every or L.PRIVATE_SCOPE in (sections or ())
    sections = set(sections or ())
    results, conditions, allergies, meds, visits = [], [], [], [], []
    if every or "labs" in sections:
        results = user_records(patient)
        if not every:
            results = latest_per_test(results)      # the hospital view shows the newest value of each test
    if every or "history" in sections:
        conditions = query("""SELECT name, diagnosed_on, is_active, notes, icd10_code FROM conditions
                              WHERE user_id = %s AND (is_sensitive = FALSE OR %s)""", (uid, private))
        meds = query("""SELECT name, dose, how_often, kind, reason, start_date, end_date FROM medications
                        WHERE user_id = %s AND (is_sensitive = FALSE OR %s)""", (uid, private))
    elif "summary" in sections:
        conditions = active_conditions(uid, private)
        meds = current_medications(uid, private)
    if every or sections & {"summary", "history"}:
        allergies = allergies_of(uid, "substance, reaction, severity", worst_first=True)
    docs = []
    if every or "documents" in sections:
        import documents as D
        docs = D.documents_of(uid, private)
    if every or "visits" in sections:
        visits = query("""SELECT v.visit_date, v.diagnosis, v.icd10_code, v.treatment, v.notes, v.follow_up, v.created_at,
                                 h.name AS hospital_name, h.hfr_id, s.name AS staff_name, s.hpr_id, s.registration_no
                          FROM visit_records v JOIN hospitals h ON h.hospital_id = v.hospital_id JOIN staff s ON s.staff_id = v.staff_id
                          WHERE v.patient_id = %s ORDER BY v.visit_date""", (uid,))
    return fhir_export.build_bundle(patient, results, conditions, allergies, meds, visits, documents=docs)


def fhir_response(bundle, filename):
    import json
    from flask import Response
    return Response(json.dumps(bundle, indent=2, ensure_ascii=False), mimetype="application/fhir+json",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@bp.route("/export/fhir.json")
@login_required
def export_fhir():
    """The whole record as FHIR R4, for another app, a doctor's system or ABDM later (version 4.2)."""
    p = patient_row(g.user["user_id"])
    return fhir_response(fhir_bundle_for(p), f"health-record-fhir-{date.today()}.json")


@bp.route("/hospital/patient/<int:request_id>/fhir.json")
@staff_required(*L.VIEW_ROLES)
def staff_patient_fhir(request_id):
    """The approved sections only, as FHIR R4, for the hospital's own system. Written to the access log."""
    r, stop = active_request(request_id)
    if stop:
        return stop
    sections = r["scopes"].split(",")          # includes the private-records marker when the patient allowed it
    p = patient_row(r["patient_id"])
    bundle = fhir_bundle_for(p, sections)
    log_view(r, "export:fhir")
    commit()
    return fhir_response(bundle, f"medilocker-{(p['locker_id'] or '')[-4:]}-{date.today()}.json")


@bp.route("/hospital/patient/<int:request_id>")
@staff_required(*L.VIEW_ROLES)
def staff_patient(request_id):
    r, stop = active_request(request_id)
    if stop:
        return stop
    sections = L.view_sections(r["scopes"])
    private = L.PRIVATE_SCOPE in r["scopes"].split(",")
    section = request.args.get("section", "summary")
    if section not in sections:
        section = "summary"
    patient = patient_row(r["patient_id"])
    log_view(r, section)
    commit()
    reported = query("""SELECT e.*, h.name AS hospital_name, s.name AS staff_name, vs.name AS verifier_name
                        FROM reported_history e JOIN hospitals h ON h.hospital_id = e.hospital_id
                        JOIN staff s ON s.staff_id = e.staff_id LEFT JOIN staff vs ON vs.staff_id = e.verified_by_staff_id
                        WHERE e.patient_id = %s AND (e.hospital_id = %s OR %s)
                        ORDER BY e.created_at DESC""", (r["patient_id"], r["hospital_id"], "visits" in sections))
    guardians = query("""SELECT u.user_id, u.name, l.relationship FROM guardian_links l JOIN users u ON u.user_id = l.guardian_user_id
                         WHERE l.patient_id = %s AND l.status = 'ACTIVE' ORDER BY u.name""", (r["patient_id"],))
    return render_template(
        "hospital/patient.html", r=r, patient=patient, sections=sections, section=section, icd10=STD.ICD10, loinc=STD.LOINC,
        reused={x["test_id"] for x in query("SELECT test_id FROM result_reuse WHERE request_id = %s", (request_id,))},
        labels=L.SHORT_SECTIONS, data=section_data(patient, section, private), reported=reported, guardians=guardians,
        private=private,
        age=calc_age(patient["date_of_birth"], date.today()), categories=L.HISTORY_CATEGORIES, reporters=L.REPORTERS,
        relationships=L.RELATIONSHIPS, can_history=g.staff["role"] in L.HISTORY_ROLES,
        can_visit=g.staff["role"] in L.VISIT_ROLES, errors=session.pop("ml_form_errors", {}),
        form=session.pop("ml_form", {}))


def back_with_error(request_id, key, message):
    session["ml_form_errors"] = {key: message}
    session["ml_form"] = {k: v for k, v in request.form.items() if k != "csrf_token"}
    return redirect(url_for("ml.staff_patient", request_id=request_id, section=request.form.get("section", "summary")) + f"#{key}")


@bp.route("/hospital/patient/<int:request_id>/doc/<int:doc_id>")
@staff_required(*L.VIEW_ROLES)
def staff_document(request_id, doc_id):
    """A document from the patient's vault, when the request includes documents. Written to the access log."""
    import documents as D
    r, stop = active_request(request_id)
    if stop:
        return stop
    if "documents" not in r["scopes"].split(","):
        abort(403, "This request does not include documents.")
    resp = D.file_response(doc_id, r["patient_id"], L.PRIVATE_SCOPE in r["scopes"].split(","))
    log_view(r, "document")
    commit()
    return resp


@bp.route("/hospital/patient/<int:request_id>/reuse", methods=["POST"])
@staff_required(*L.VIEW_ROLES)
def staff_reuse_result(request_id):
    """Pilot measure (version 5.0): this result was used instead of repeating the test."""
    r, stop = active_request(request_id)
    if stop:
        return stop
    tid = request.form.get("test_id", type=int)
    if "labs" not in r["scopes"].split(",") or not query_one(
            "SELECT 1 AS x FROM health_records WHERE user_id = %s AND test_id = %s", (r["patient_id"], tid)):
        abort(400)
    if not query_one("SELECT 1 AS x FROM result_reuse WHERE request_id = %s AND test_id = %s", (request_id, tid)):
        insert("INSERT INTO result_reuse (request_id, hospital_id, staff_id, test_id, at) VALUES (%s, %s, %s, %s, %s)",
               (request_id, r["hospital_id"], g.staff["staff_id"], tid, now()))
        commit()
    flash("Noted: this result was used, so the test was not repeated. Thank you, it helps measure the pilot.", "success")
    return redirect(url_for("ml.staff_patient", request_id=request_id, section="labs"))


@bp.route("/hospital/patient/<int:request_id>/history", methods=["POST"])
@staff_required(*L.HISTORY_ROLES)
def staff_add_history(request_id):
    r, stop = active_request(request_id)
    if stop:
        return stop
    f = request.form
    kind = f.get("reporter_type", "")
    category = f.get("category", "")
    text = clean_text(f.get("text"), 1000)
    name, relationship = None, None
    if kind == "PATIENT":
        name = query_one("SELECT name FROM users WHERE user_id = %s", (r["patient_id"],))["name"]
    elif kind == "GUARDIAN":
        gl = query_one("""SELECT u.name, l.relationship FROM guardian_links l JOIN users u ON u.user_id = l.guardian_user_id
                          WHERE l.patient_id = %s AND l.guardian_user_id = %s AND l.status = 'ACTIVE'""",
                       (r["patient_id"], f.get("guardian_id", type=int)))
        if gl:
            name, relationship = gl["name"], gl["relationship"]
    elif kind == "OTHER":
        name, relationship = clean_text(f.get("reporter_name"), 100), clean_text(f.get("relationship"), 30)
    err = ((None if kind in L.REPORTERS else "Choose who is telling you this.")
           or (None if name else "Choose the guardian, or type the name of the person telling you this.")
           or (None if kind != "OTHER" or relationship else "Type how this person is related to the patient.")
           or (None if category in L.HISTORY_CATEGORIES else "Choose what it is about.")
           or (None if text else "Write down what was said."))
    if err:
        return back_with_error(request_id, "history", err)
    insert("""INSERT INTO reported_history (patient_id, hospital_id, staff_id, request_id, reporter_type, reporter_name,
                                            relationship, category, text, created_at)
              VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
           (r["patient_id"], r["hospital_id"], g.staff["staff_id"], request_id, kind, enc(name), relationship, category,
            enc(text), now()))
    log_view(r, "write:history")
    commit()
    flash(f"Saved, marked as told by {name}. A doctor can verify it.", "success")
    return redirect(url_for("ml.staff_patient", request_id=request_id, section=f.get("section", "summary")) + "#reported")


@bp.route("/hospital/patient/<int:request_id>/history/<int:entry_id>/verify", methods=["POST"])
@staff_required(*L.VISIT_ROLES)
def staff_verify_history(request_id, entry_id):
    r, stop = active_request(request_id)
    if stop:
        return stop
    n = execute("""UPDATE reported_history SET verified_by_staff_id = %s, verified_at = %s
                   WHERE entry_id = %s AND patient_id = %s AND hospital_id = %s AND verified_by_staff_id IS NULL""",
                (g.staff["staff_id"], now(), entry_id, r["patient_id"], r["hospital_id"]))
    if n:
        log_view(r, "verify")
    commit()
    flash_done(n, "Marked as verified by you.", "That entry was not found or is already verified.")
    return redirect(url_for("ml.staff_patient", request_id=request_id, section=request.form.get("section", "summary")) + "#reported")


@bp.route("/hospital/patient/<int:request_id>/visit", methods=["POST"])
@staff_required(*L.VISIT_ROLES)
def staff_add_visit(request_id):
    r, stop = active_request(request_id)
    if stop:
        return stop
    f = request.form
    patient = patient_row(r["patient_id"])
    visit_date, err = parse_date(f.get("visit_date"), "visit date")
    follow_up, err2 = (parse_date(f.get("follow_up"), "follow-up date") if f.get("follow_up") else (None, None))
    diagnosis = clean_text(f.get("diagnosis"), 255)
    icd10_code, code_err = STD.clean_any_icd10(f.get("icd10_code"))
    treatment = (f.get("treatment") or "").strip()[:2000] or None
    notes = (f.get("notes") or "").strip()[:2000] or None
    err = (err or (None if visit_date <= date.today() else "The visit date cannot be in the future.")
           or (None if visit_date >= patient["date_of_birth"] else "The visit date cannot be before the patient's birth.")
           or err2 or (None if not follow_up or follow_up >= visit_date else "The follow-up must be on or after the visit date.")
           or (None if diagnosis else "Write the diagnosis or reason for the visit.") or code_err)
    if err:
        return back_with_error(request_id, "visit", err)
    rec = {"patient_id": r["patient_id"], "hospital_id": r["hospital_id"], "staff_id": g.staff["staff_id"],
           "visit_date": visit_date, "diagnosis": diagnosis, "treatment": treatment, "notes": notes, "follow_up": follow_up,
           "icd10_code": icd10_code}
    insert("""INSERT INTO visit_records (patient_id, hospital_id, staff_id, request_id, visit_date, diagnosis, icd10_code,
                                         treatment, notes, follow_up, seal, created_at)
              VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
           (r["patient_id"], r["hospital_id"], g.staff["staff_id"], request_id, visit_date, enc(diagnosis), icd10_code,
            enc(treatment), enc(notes), follow_up, L.seal(rec, app.secret_key), now()))
    log_view(r, "write:visit")
    commit()
    flash("Visit record signed and added to the patient's MediLocker.", "success")
    return redirect(url_for("ml.staff_patient", request_id=request_id, section=f.get("section", "summary")))

# ====================================================================== staff: break-glass


@bp.route("/hospital/emergency", methods=["GET", "POST"])
@staff_required(*L.EMERGENCY_ROLES)
def staff_emergency():
    s = g.staff
    error = None
    f = request.form
    if request.method == "POST":
        reason = clean_text(f.get("reason"), 500)
        second = query_one("""SELECT staff_id, staff_id AS id, name, role, password_hash, failed_logins, locked_until, is_active,
                                     totp_secret, totp_last_step, backup_hashes FROM staff
                              WHERE hospital_id = %s AND username = %s""",
                           (s["hospital_id"], f.get("second_username", "").strip()))
        patient, error = find_patient(f.get("locker"), s["staff_id"])
        if not error and len(reason or "") < L.MIN_REASON:
            error = f"Write the reason in at least {L.MIN_REASON} characters (for example: unconscious after a road accident, no family present)."
        if not error:
            error = locked_message(second)
        if not error:
            ok = (second and second["is_active"] and second["staff_id"] != s["staff_id"] and second["role"] in L.CONFIRM_ROLES
                  and check_password_hash(second["password_hash"], f.get("second_password", ""))
                  and second["totp_secret"] and check_second_step("staff", second, f.get("second_code")))
            if not ok:
                if second and second["staff_id"] != s["staff_id"]:
                    record_failed_staff(second)
                else:
                    check_password_hash(DUMMY_HASH, f.get("second_password", ""))
                error = ("The second person must be another doctor, nurse or admin of this hospital, "
                         "typing their own username, password and the code from their authenticator app.")
        if not error:
            t = now()
            rid = insert("""INSERT INTO access_requests (patient_id, hospital_id, staff_id, purpose, scopes, hours, kind,
                                                         status, decided_via, reason, confirmed_by_staff_id, created_at,
                                                         decided_at, expires_at)
                            VALUES (%s, %s, %s, 'emergency', 'summary', %s, 'EMERGENCY', 'APPROVED', 'BREAK_GLASS', %s, %s, %s, %s, %s)""",
                         (patient["user_id"], s["hospital_id"], s["staff_id"], L.EMERGENCY_HOURS, enc(reason), second["staff_id"],
                          t, t, t + timedelta(hours=L.EMERGENCY_HOURS)))
            commit()
            notify_emergency(patient, s["hospital_name"], t)
            flash(f"Emergency access open for {L.EMERGENCY_HOURS} hours: emergency summary only. "
                  "The patient and their guardians have been told, and your admin will review it.", "warning")
            return redirect(url_for("ml.staff_patient", request_id=rid))
    return render_template("hospital/emergency.html", error=error, form=f, min_reason=L.MIN_REASON,
                           hours=L.EMERGENCY_HOURS, locker_text=request.values.get("locker", ""))


def notify_emergency(patient, hospital_name, t):
    """Email the patient and their guardians (confirmed addresses only). Never fails the access itself."""
    when = f"{nice_date(t.date())} at {t:%H:%M}"
    people = [(patient["email"], patient["email_verified"], patient["name"], False)]
    people += [(r["email"], r["email_verified"], r["name"], True) for r in query(
        """SELECT u.email, u.email_verified, u.name FROM guardian_links l JOIN users u ON u.user_id = l.guardian_user_id
           WHERE l.patient_id = %s AND l.status = 'ACTIVE'""", (patient["user_id"],))]
    for email, verified, name, is_guardian in people:
        if not (email and verified):
            continue
        subject, body = L.emergency_email(name.split(" ")[0], patient["name"].split(" ")[0], hospital_name, when, is_guardian)
        try:
            mailer.send(email, subject, body)
        except OSError:
            app.logger.exception("Could not send the emergency access email")

# ====================================================================== staff: admin


@bp.route("/hospital/staff", methods=["GET", "POST"])
@staff_required("ADMIN")
def staff_admin():
    s = g.staff
    error, shown = None, None
    f = request.form
    if request.method == "POST":
        action = f.get("action")
        target = query_one("SELECT * FROM staff WHERE staff_id = %s AND hospital_id = %s",
                           (f.get("id", type=int), s["hospital_id"])) if action not in ("add", "hfr") else None
        if action == "hfr":
            hfr, error = STD.clean_hfr(f.get("hfr_id"))
            if not error:
                execute("UPDATE hospitals SET hfr_id = %s WHERE hospital_id = %s", (hfr, s["hospital_id"]))
                commit()
                flash("Health Facility Registry ID saved." if hfr else "HFR ID removed.", "success")
                return redirect(url_for("ml.staff_admin"))
        elif action == "add":
            username, name, role = f.get("username", "").strip(), clean_text(f.get("name"), 100), f.get("role", "")
            hpr, hpr_err = STD.clean_hpr(f.get("hpr_id"))
            error = (check_username(username) or (None if name else "Type the person's name.")
                     or (None if role in L.ROLES else "Choose a role.") or hpr_err)
            if not error and query_one("SELECT 1 AS x FROM staff WHERE hospital_id = %s AND username = %s",
                                       (s["hospital_id"], username)):
                error = "That username is already used in this hospital."
            if not error:
                pw = L.new_temp_password()
                insert("""INSERT INTO staff (hospital_id, username, name, role, registration_no, hpr_id, password_hash)
                          VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                       (s["hospital_id"], username, name, role, clean_text(f.get("registration_no"), 40), hpr,
                        generate_password_hash(pw)))
                commit()
                shown = {"username": username, "password": pw, "what": "New account"}
        elif target is None:
            error = "That staff member was not found."
        elif action in ("deactivate", "activate"):
            if target["staff_id"] == s["staff_id"]:
                error = "You cannot switch off your own account."
            else:
                execute("UPDATE staff SET is_active = %s WHERE staff_id = %s", (action == "activate", target["staff_id"]))
                commit()
                flash(f"{target['name']} {'can log in again' if action == 'activate' else 'can no longer log in'}.", "success")
                return redirect(url_for("ml.staff_admin"))
        elif action == "reset":
            pw = L.new_temp_password()
            execute("""UPDATE staff SET password_hash = %s, must_change_password = TRUE, failed_logins = 0, locked_until = NULL
                       WHERE staff_id = %s""", (generate_password_hash(pw), target["staff_id"]))
            commit()
            shown = {"username": target["username"], "password": pw, "what": "New temporary password"}
        elif action == "hpr":
            hpr, error = STD.clean_hpr(f.get("hpr_id"))
            if not error:
                execute("UPDATE staff SET hpr_id = %s WHERE staff_id = %s", (hpr, target["staff_id"]))
                commit()
                flash(f"HPR ID saved for {target['name']}." if hpr else f"HPR ID removed for {target['name']}.", "success")
                return redirect(url_for("ml.staff_admin"))
        elif action == "reset_2fa":
            if target["staff_id"] == s["staff_id"]:
                error = "Use your own Two-step sign-in page; another admin can reset yours."
            else:
                execute("""UPDATE staff SET totp_secret = NULL, totp_pending = NULL, totp_last_step = NULL, backup_hashes = NULL
                           WHERE staff_id = %s""", (target["staff_id"],))
                commit()
                flash(f"Two-step sign-in reset for {target['name']}. They set it up again at their next login.", "success")
                return redirect(url_for("ml.staff_admin"))
        else:
            abort(400)
    people = query("""SELECT staff_id, username, name, role, registration_no, hpr_id, is_active, must_change_password, locked_until,
                             totp_secret IS NOT NULL AS two_step
                      FROM staff WHERE hospital_id = %s ORDER BY is_active DESC, role, name""", (s["hospital_id"],))
    hfr = query_one("SELECT hfr_id FROM hospitals WHERE hospital_id = %s", (s["hospital_id"],))["hfr_id"]
    return render_template("hospital/staff.html", people=people, roles=L.ROLES, error=error, shown=shown, form=f, hfr=hfr)


@bp.route("/hospital/reviews", methods=["GET", "POST"])
@staff_required("ADMIN")
def staff_reviews():
    s = g.staff
    if request.method == "POST":
        n = execute("""UPDATE access_requests SET reviewed_at = %s, review_note = %s
                       WHERE request_id = %s AND hospital_id = %s AND kind = 'EMERGENCY' AND reviewed_at IS NULL""",
                    (now(), clean_text(request.form.get("note"), 255) or "Reviewed", request.form.get("id", type=int),
                     s["hospital_id"]))
        commit()
        flash_done(n, "Marked as reviewed.", "That emergency access was not found or is already reviewed.")
        return redirect(url_for("ml.staff_reviews"))
    t = now()
    emergencies = [describe(r, t) for r in query("""
        SELECT r.*, h.name AS hospital_name, st.name AS staff_name, st.role AS staff_role,
               c.name AS confirmer_name, c.role AS confirmer_role, u.name AS patient_name, u.locker_id
        FROM access_requests r JOIN hospitals h ON h.hospital_id = r.hospital_id JOIN staff st ON st.staff_id = r.staff_id
        LEFT JOIN staff c ON c.staff_id = r.confirmed_by_staff_id JOIN users u ON u.user_id = r.patient_id
        WHERE r.hospital_id = %s AND r.kind = 'EMERGENCY' ORDER BY r.reviewed_at IS NOT NULL, r.created_at DESC""",
        (s["hospital_id"],))]
    for r in emergencies:
        r["masked"] = L.mask_name(r["patient_name"])
        r["locker_end"] = (r["locker_id"] or "")[-4:]
    log = query("""SELECT a.at, a.section, st.name AS staff_name, st.role AS staff_role, u.name AS patient_name, u.locker_id
                   FROM access_log a JOIN staff st ON st.staff_id = a.staff_id JOIN users u ON u.user_id = a.patient_id
                   WHERE a.hospital_id = %s ORDER BY a.at DESC, a.log_id DESC LIMIT 100""", (s["hospital_id"],))
    for a in log:
        a["masked"] = L.mask_name(a["patient_name"])
        a["locker_end"] = (a["locker_id"] or "")[-4:]
        a["who"] = L.staff_title(a["staff_name"], a["staff_role"])
    return render_template("hospital/reviews.html", emergencies=emergencies, log=log, sections=L.SHORT_SECTIONS,
                           watch=watch_list(s["hospital_id"], t), watch_limits=(L.WATCH_PATIENTS_PER_DAY, L.WATCH_EMERGENCIES_PER_WEEK))


@bp.route("/hospital/pilot")
@staff_required("ADMIN")
def staff_pilot():
    """Pilot measures (version 5.0, phase 4): how MediLocker is used at this hospital and what it saves."""
    s = g.staff
    days = request.args.get("days", 90, type=int)
    days = days if days in (30, 90, 365) else 90
    since = now() - timedelta(days=days)
    hid = s["hospital_id"]
    reqs = query("""SELECT kind, status, decided_via, created_at, decided_at, patient_id FROM access_requests
                    WHERE hospital_id = %s AND created_at >= %s""", (hid, since))
    normal = [r for r in reqs if r["kind"] == "REQUEST"]
    approved = [r for r in normal if r["status"] in ("APPROVED", "REVOKED") and r["decided_at"]]
    waits = sorted((r["decided_at"] - r["created_at"]).total_seconds() / 60 for r in approved)
    median = (waits[len(waits) // 2] if len(waits) % 2 else (waits[len(waits) // 2 - 1] + waits[len(waits) // 2]) / 2) if waits else None
    log = {r["section"]: r["n"] for r in query("""SELECT section, COUNT(*) AS n FROM access_log WHERE hospital_id = %s AND at >= %s
                                                   GROUP BY section""", (hid, since))}
    measures = {
        "requests": len(normal), "approved": len(approved),
        "approval_rate": f"{round(100 * len(approved) / len(normal))}%" if normal else "—",
        "by_code": sum(1 for r in approved if r["decided_via"] == "CODE"),
        "refused": sum(1 for r in normal if r["status"] == "DENIED"),
        "median_minutes": None if median is None else round(median, 1),
        "patients": len({r["patient_id"] for r in reqs}),
        "emergencies": sum(1 for r in reqs if r["kind"] == "EMERGENCY"),
        "reused": query_one("SELECT COUNT(*) AS n FROM result_reuse WHERE hospital_id = %s AND at >= %s", (hid, since))["n"],
        "views": sum(n for sec, n in log.items() if not sec.startswith(("write:", "export:")) and sec not in ("verify", "document")),
        "visits_written": log.get("write:visit", 0), "history_written": log.get("write:history", 0),
        "fhir": log.get("export:fhir", 0), "documents": log.get("document", 0),
    }
    return render_template("hospital/pilot.html", m=measures, days=days)


def watch_list(hospital_id, t):
    """Unusual use for the admin to look at (version 4.1): a staff member who opened many different
    patients on one day, or who started or confirmed emergency access several times in a week."""
    since = t - timedelta(days=7)
    out = {}
    for r in query("""SELECT staff_id, DATE(at) AS day, COUNT(DISTINCT patient_id) AS n FROM access_log
                      WHERE hospital_id = %s AND at >= %s GROUP BY staff_id, DATE(at)
                      HAVING COUNT(DISTINCT patient_id) > %s""", (hospital_id, since, L.WATCH_PATIENTS_PER_DAY)):
        out.setdefault(r["staff_id"], []).append(f"opened {r['n']} different patients on {nice_date(r['day'])}")
    counts = {}
    for r in query("""SELECT staff_id, confirmed_by_staff_id FROM access_requests
                      WHERE hospital_id = %s AND kind = 'EMERGENCY' AND created_at >= %s""", (hospital_id, since)):
        for sid in (r["staff_id"], r["confirmed_by_staff_id"]):
            if sid:
                counts[sid] = counts.get(sid, 0) + 1
    for sid, n in counts.items():
        if n > L.WATCH_EMERGENCIES_PER_WEEK:
            out.setdefault(sid, []).append(f"took part in {n} emergency accesses in the last 7 days")
    if not out:
        return []
    names = {r["staff_id"]: r for r in query(f"""SELECT staff_id, name, role FROM staff
                                                WHERE staff_id IN ({",".join(["%s"] * len(out))})""", tuple(out))}
    return [{"who": L.staff_title(names[sid]["name"], names[sid]["role"]), "reasons": reasons} for sid, reasons in out.items()]
