"""Share with a doctor or carer (version 5.0, agenda change 9): a time-limited, read-only link.

- The person picks the sections (summary always; lab results, conditions and medicines history,
  hospital records, documents), how long (1, 7 or 30 days) and, if they want, a PIN of 4-8 digits
  that they tell the other person separately.
- Only a keyed hash of the link is stored: the database can't be used to rebuild a link.
- Private records are never shown through a link.
- Every opening is logged and listed for the person; they can end a link at any time.
- 5 wrong PINs end the link.
"""
import hashlib
import hmac
import secrets
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, g, redirect, render_template, request, session, url_for

import locker_logic as L
from app import app, calc_age, flash_done, login_required, note_rate, rate_limited
from db import commit, execute, insert, query, query_one
from fieldcrypt import enc
from logic import clean_text

bp = Blueprint("share", __name__)
DAYS = {1: "1 day", 7: "7 days", 30: "30 days"}
SHARE_SECTIONS = ("summary", "labs", "history", "visits", "documents")
PIN_TRIES = 5
MAX_ACTIVE = 20


def token_hash(token):
    return hmac.new(app.secret_key.encode(), b"share:" + token.encode(), hashlib.sha256).hexdigest()


def pin_hash(link_id, pin):
    return hmac.new(app.secret_key.encode(), f"share-pin:{link_id}:{pin}".encode(), hashlib.sha256).hexdigest()


def link_state(row, now):
    if row["revoked_at"]:
        return "ended"
    return "active" if now < row["expires_at"] else "expired"


@bp.route("/share", methods=["GET", "POST"])
@login_required
def share():
    user = g.user
    uid = user["user_id"]
    f = request.form
    error, new_link = None, None
    t = datetime.now().replace(microsecond=0)
    if request.method == "POST":
        action = f.get("action", "create")
        if action == "create":
            sections = ["summary"] + [s for s in SHARE_SECTIONS[1:] if s in f.getlist("sections")]
            days = f.get("days", type=int)
            pin = (f.get("pin") or "").strip()
            label = clean_text(f.get("label"), 80)
            error = ((None if days in DAYS else "Choose how long the link works.")
                     or (None if not pin or (pin.isdigit() and 4 <= len(pin) <= 8) else "A PIN is 4 to 8 digits (or leave it empty).")
                     or (None if label else "Write who the link is for, like 'Dr Mehta' or 'my brother'."))
            active = query_one("SELECT COUNT(*) AS n FROM share_links WHERE user_id = %s AND revoked_at IS NULL AND expires_at > %s",
                               (uid, t))["n"]
            if not error and active >= MAX_ACTIVE:
                error = f"You have {MAX_ACTIVE} links open. End some first."
            if not error:
                token = secrets.token_urlsafe(24)
                lid = insert("""INSERT INTO share_links (user_id, token_hash, label, scopes, created_at, expires_at)
                                VALUES (%s, %s, %s, %s, %s, %s)""",
                             (uid, token_hash(token), enc(label), ",".join(sections), t, t + timedelta(days=days)))
                if pin:
                    execute("UPDATE share_links SET pin_hash = %s WHERE link_id = %s", (pin_hash(lid, pin), lid))
                commit()
                new_link = {"url": url_for("share.view", token=token, _external=True), "label": label, "days": DAYS[days],
                            "pin": bool(pin)}
        elif action == "end":
            n = execute("UPDATE share_links SET revoked_at = %s WHERE link_id = %s AND user_id = %s AND revoked_at IS NULL",
                        (t, f.get("id", type=int), uid))
            commit()
            flash_done(n, "The link no longer works.", "That link was not found or had already ended.")
            return redirect(url_for("share.share"))
        else:
            abort(400)
    links = query("""SELECT l.*, (SELECT COUNT(*) FROM share_views v WHERE v.link_id = l.link_id) AS views,
                            (SELECT MAX(at) FROM share_views v WHERE v.link_id = l.link_id) AS last_view
                     FROM share_links l WHERE l.user_id = %s ORDER BY l.created_at DESC LIMIT 50""", (uid,))
    for li in links:
        li["state"] = link_state(li, t)
        li["sections_text"] = L.sections_text(li["scopes"])
    return render_template("share.html", share_links=links, days=DAYS, sections={k: L.SECTIONS[k] for k in SHARE_SECTIONS},
                           error=error, form=f, new_link=new_link)


def open_link(token):
    row = query_one("SELECT * FROM share_links WHERE token_hash = %s", (token_hash(token),))
    if row is None or link_state(row, datetime.now()) != "active":
        abort(404, "This link does not work any more: it has expired or was ended. Ask for a new one.")
    return row


@bp.route("/s/<token>", methods=["GET", "POST"])
def view(token):
    """What a doctor or carer sees: read-only, the chosen sections, without private records."""
    import documents as D
    import medilocker as M
    row = open_link(token)
    key = f"share_ok_{row['link_id']}"
    error = None
    if row["pin_hash"] and not session.get(key):
        if request.method == "POST":
            error = rate_limited("code")
            if not error and hmac.compare_digest(pin_hash(row["link_id"], (request.form.get("pin") or "").strip()), row["pin_hash"]):
                session[key] = True
                return redirect(url_for("share.view", token=token))
            if not error:
                note_rate("code")
                tries = row["pin_tries"] + 1
                execute("UPDATE share_links SET pin_tries = %s, revoked_at = CASE WHEN %s >= %s THEN %s ELSE revoked_at END "
                        "WHERE link_id = %s", (tries, tries, PIN_TRIES, datetime.now().replace(microsecond=0), row["link_id"]))
                commit()
                error = ("Too many wrong PINs: this link no longer works." if tries >= PIN_TRIES
                         else f"That PIN is not right. {PIN_TRIES - tries} tries left.")
        return render_template("share_pin.html", error=error)
    patient = M.patient_row(row["user_id"])
    sections = row["scopes"].split(",")
    data = {s: M.section_data(patient, s, private=False) for s in sections if s in L.SECTIONS}
    insert("INSERT INTO share_views (link_id, at) VALUES (%s, %s)", (row["link_id"], datetime.now().replace(microsecond=0)))
    commit()
    return render_template("share_view.html", patient=patient, data=data, sections=sections, labels=L.SHORT_SECTIONS,
                           age=calc_age(patient["date_of_birth"], date.today()), until=row["expires_at"], token=token,
                           categories=D.CATEGORIES)


@bp.route("/s/<token>/doc/<int:doc_id>")
def view_document(token, doc_id):
    import documents as D
    row = open_link(token)
    if (row["pin_hash"] and not session.get(f"share_ok_{row['link_id']}")) or "documents" not in row["scopes"].split(","):
        abort(404)
    resp = D.file_response(doc_id, row["user_id"], include_private=False)
    insert("INSERT INTO share_views (link_id, at) VALUES (%s, %s)", (row["link_id"], datetime.now().replace(microsecond=0)))
    commit()
    return resp
