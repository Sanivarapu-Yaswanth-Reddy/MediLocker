"""Family profiles and children's lockers (version 5.0, agenda change 9).

A parent adds a child's profile and switches between "me" and the child from the Family page.
While they look after the child, every page (results, record, MediLocker...) shows the child's
record; the pages about the parent's own account (profile, password, two-step sign-in) stay theirs.

- A child's profile has no password of its own and can't sign in. It has its own MediLocker number;
  the parent is its guardian, so hospital requests for the child come to the parent.
- The parent's consent is recorded for the child (DPDP Act: verifiable consent of a parent).
- Adult reference ranges and check-up plans are not used for children (ranges start at 18).
- At 18, control passes to the young person: the parent makes a one-time handover code; the young
  person claims the profile at /claim with their own username, password and consent. The parent is
  then no longer linked; the young person can invite them as a guardian if they want.
"""
import hashlib
import hmac
import secrets
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import privacy as P
from app import (ADULT_AGE, CODE_ALPHABET, GENDERS, app, assign_locker_id, erase_account, login_required,
                 new_recovery_code, normalise_code, note_rate, rate_limited, record_consent, show_recovery_code)
from db import commit, execute, insert, query, query_one
from logic import calc_age, check_password, check_username, parse_date

bp = Blueprint("fam", __name__)
MAX_CHILDREN = 10
HANDOVER_DAYS = 30


def children_of(user_id):
    rows = query("""SELECT user_id, name, date_of_birth, gender, locker_id, handover_expires FROM users
                    WHERE managed_by = %s ORDER BY date_of_birth""", (user_id,))
    today = date.today()
    for c in rows:
        c["age"] = calc_age(c["date_of_birth"], today)
        c["adult"] = c["age"] >= ADULT_AGE
    return rows


def handover_hash(code):
    return hmac.new(app.secret_key.encode(), b"handover:" + normalise_code(code).encode(), hashlib.sha256).hexdigest()


def new_handover_code():
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(12))
    return "-".join(raw[i:i + 4] for i in range(0, 12, 4))


def own_child(child_id):
    child = query_one("SELECT user_id, name, date_of_birth FROM users WHERE user_id = %s AND managed_by = %s",
                      (child_id, g.owner["user_id"]))
    if child is None:
        abort(404)
    return child


@bp.route("/family")
@login_required
def family():
    return render_template("family.html", children=children_of(g.owner["user_id"]), genders=GENDERS,
                           acting=session.get("acting_for"), form={}, error=None, code=None, adult_age=ADULT_AGE,
                           max_dob=date.today().isoformat(), min_dob=date(date.today().year - ADULT_AGE, 1, 1).isoformat())


@bp.route("/family/add", methods=["POST"])
@login_required
def add_child():
    owner = g.owner
    f = request.form
    name = " ".join(f.get("name", "").split())
    dob, err = parse_date(f.get("date_of_birth"), "date of birth")
    gender = f.get("gender", "")
    today = date.today()
    error = (err or (None if 1 <= len(name) <= 100 else "Please enter the child's name (up to 100 characters).")
             or (None if dob <= today else "The date of birth cannot be in the future.")
             or (None if calc_age(dob, today) < ADULT_AGE else
                 f"Family profiles are for children under {ADULT_AGE}. An adult makes their own account and can add you as a guardian.")
             or (None if gender in GENDERS else "Please choose a gender.")
             or (None if f.get("consent") == "yes" else "Tick the box to give your consent as the parent or legal guardian."))
    if not error and len(children_of(owner["user_id"])) >= MAX_CHILDREN:
        error = f"At most {MAX_CHILDREN} children's profiles per account."
    if error:
        return render_template("family.html", children=children_of(owner["user_id"]), genders=GENDERS,
                               acting=session.get("acting_for"), form=f, error=error, code=None, adult_age=ADULT_AGE,
                               max_dob=today.isoformat(), min_dob=date(today.year - ADULT_AGE, 1, 1).isoformat()), 400
    for _ in range(20):
        username = "child-" + secrets.token_hex(6)
        if not query_one("SELECT 1 AS x FROM users WHERE username = %s", (username,)):
            break
    cid = insert("""INSERT INTO users (username, password_hash, name, date_of_birth, gender, activity_level, managed_by, notice_version)
                    VALUES (%s, %s, %s, %s, %s, 'Moderate', %s, %s)""",
                 (username, generate_password_hash(secrets.token_urlsafe(32)),     # a password no one knows: it can't sign in
                  name, dob, gender, owner["user_id"], P.NOTICE_VERSION))
    assign_locker_id(cid)
    record_consent(cid, "ACCOUNT", "GIVEN", given_by=owner["user_id"])
    record_consent(cid, "MEDILOCKER", "GIVEN", given_by=owner["user_id"])
    insert("""INSERT INTO guardian_links (patient_id, guardian_user_id, relationship, status, created_at)
              VALUES (%s, %s, 'Parent', 'ACTIVE', %s)""", (cid, owner["user_id"], datetime.now().replace(microsecond=0)))
    commit()
    session["acting_for"] = cid
    flash(f"{name}'s profile is ready, with its own MediLocker number. You are now looking after {name}'s record; "
          "switch back to yourself from the bar at the top.", "success")
    return redirect(url_for("dashboard"))


@bp.route("/family/switch", methods=["POST"])
@login_required
def switch():
    who = request.form.get("id", "")
    if who == "me":
        session.pop("acting_for", None)
        flash("You are looking at your own record again.", "info")
        return redirect(url_for("dashboard"))
    child = own_child(request.form.get("id", type=int))
    if calc_age(child["date_of_birth"], date.today()) >= ADULT_AGE:
        flash(f"{child['name']} is {ADULT_AGE} or older: hand the profile over instead.", "info")
        return redirect(url_for("fam.family"))
    session["acting_for"] = child["user_id"]
    flash(f"You are now looking after {child['name']}'s record.", "info")
    return redirect(url_for("dashboard"))


@bp.route("/family/handover", methods=["POST"])
@login_required
def handover():
    child = own_child(request.form.get("id", type=int))
    if calc_age(child["date_of_birth"], date.today()) < ADULT_AGE:
        flash(f"The profile can be handed over once {child['name']} is {ADULT_AGE}.", "error")
        return redirect(url_for("fam.family"))
    code = new_handover_code()
    execute("UPDATE users SET handover_hash = %s, handover_expires = %s WHERE user_id = %s",
            (handover_hash(code), datetime.now() + timedelta(days=HANDOVER_DAYS), child["user_id"]))
    commit()
    today = date.today()
    return render_template("family.html", children=children_of(g.owner["user_id"]), genders=GENDERS,
                           acting=session.get("acting_for"), form={}, error=None, adult_age=ADULT_AGE,
                           code={"name": child["name"], "code": code, "days": HANDOVER_DAYS, "url": url_for("fam.claim", _external=True)},
                           max_dob=today.isoformat(), min_dob=date(today.year - ADULT_AGE, 1, 1).isoformat())


@bp.route("/family/delete", methods=["POST"])
@login_required
def delete_child():
    child = own_child(request.form.get("id", type=int))
    if not check_password_hash(g.owner["password_hash"], request.form.get("current_password", "")):
        flash("Your password is not correct. Nothing was deleted.", "error")
        return redirect(url_for("fam.family"))
    erase_account(child["user_id"])
    commit()
    if session.get("acting_for") == child["user_id"]:
        session.pop("acting_for", None)
    flash(f"{child['name']}'s profile and all of its data have been deleted.", "info")
    return redirect(url_for("fam.family"))


@bp.route("/claim", methods=["GET", "POST"])
def claim():
    """A young person (18+) takes over the profile their parent kept, with the parent's handover code."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    error = None
    f = request.form
    if request.method == "POST":
        username = f.get("username", "").strip()
        password = f.get("password", "")
        error = rate_limited("forgot")
        child = None
        if not error:
            child = query_one("""SELECT user_id, name, date_of_birth, managed_by FROM users
                                 WHERE handover_hash = %s AND handover_expires > %s AND managed_by IS NOT NULL""",
                              (handover_hash(f.get("code", "")), datetime.now()))
            if child is None:
                note_rate("forgot")
                error = "That handover code is not right or has expired. Ask your parent for a new one."
        if not error:
            error = (None if calc_age(child["date_of_birth"], date.today()) >= ADULT_AGE else "The profile can be claimed at 18.")
        if not error:
            error = (check_username(username) or check_password(password, username)
                     or (None if password == f.get("confirm_password", "") else "The two passwords do not match.")
                     or (None if f.get("consent") == "yes" else "Please read the privacy notice and tick the box to agree to it."))
        if not error and query_one("SELECT 1 AS x FROM users WHERE username = %s", (username,)):
            error = "That username is already taken. Please choose another."
        if not error:
            code = new_recovery_code()
            parent = child["managed_by"]
            execute("""UPDATE users SET username = %s, password_hash = %s, recovery_hash = %s, managed_by = NULL,
                              handover_hash = NULL, handover_expires = NULL, notice_version = %s WHERE user_id = %s""",
                    (username, generate_password_hash(password), generate_password_hash(normalise_code(code)),
                     P.NOTICE_VERSION, child["user_id"]))
            # the parent's link ends: the young person decides whether to invite them again as a guardian
            execute("UPDATE users SET nominee_link_id = NULL WHERE nominee_link_id IN "
                    "(SELECT link_id FROM guardian_links WHERE patient_id = %s AND guardian_user_id = %s)", (child["user_id"], parent))
            execute("DELETE FROM guardian_links WHERE patient_id = %s AND guardian_user_id = %s", (child["user_id"], parent))
            record_consent(child["user_id"], "ACCOUNT", "GIVEN")
            record_consent(child["user_id"], "MEDILOCKER", "GIVEN")
            commit()
            session.clear()
            flash(f"Welcome, {child['name']}: the profile is yours now. Save your recovery code, then log in. "
                  "Your parent no longer sees your record; you can add them as a guardian on the MediLocker page.", "success")
            return show_recovery_code(code, username)
    return render_template("claim.html", error=error, form=f)
