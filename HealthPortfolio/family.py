"""Family profiles (version 5.0, agenda change 9).

A parent adds a child's profile and switches between "me" and the child from the Family page.
While they look after the child, every page (results, record, documents...) shows the child's
record; the pages about the parent's own account (profile, password, two-step sign-in) stay theirs.

- A child's profile has no password of its own and can't sign in.
- The parent's consent is recorded for the child (DPDP Act: verifiable consent of a parent).
- Adult reference ranges are not used for children (ranges start at 18), so no check-ups are suggested from them.
- At 18, control passes to the young person: the parent makes a one-time handover code; the young
  person claims the profile at /claim with their own username, password and consent. The parent is
  then no longer linked.

Linked accounts (version 6.1): two adults with their own accounts can link them to keep an eye on
each other's health. One sends a request with the other's username and says how they are related;
nothing is shared until the other person accepts (and says how they are related in turn). Both then
see each other's record read-only, in the same layout as the doctor's report. Either can unlink at
any time. A child's profile can't be linked: the parent already looks after it.
"""
import hashlib
import hmac
import secrets
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import privacy as P
from app import (ADULT_AGE, CODE_ALPHABET, GENDERS, app, erase_account, login_required,
                 new_recovery_code, normalise_code, note_rate, rate_limited, record_consent, show_recovery_code)
from db import commit, execute, insert, query, query_one
from logic import calc_age, check_password, check_username, parse_date

bp = Blueprint("fam", __name__)
MAX_CHILDREN = 10
HANDOVER_DAYS = 30
MAX_LINKS = 20            # linked accounts, sent and received, per person

# How the person who sends a request describes the other ("Asha is my Mother"), and the relation
# suggested to the other person when they accept ("Ravi is my Child").
RELATIONS = ("Mother", "Father", "Parent", "Son", "Daughter", "Child", "Husband", "Wife", "Partner",
             "Brother", "Sister", "Sibling", "Grandparent", "Grandchild", "Relative", "Friend", "Carer", "Other")
_INVERSE = {"Mother": "Child", "Father": "Child", "Parent": "Child", "Son": "Parent", "Daughter": "Parent",
            "Child": "Parent", "Husband": "Partner", "Wife": "Partner", "Partner": "Partner", "Brother": "Sibling",
            "Sister": "Sibling", "Sibling": "Sibling", "Grandparent": "Grandchild", "Grandchild": "Grandparent"}
_GENDERED = {"Parent": ("Father", "Mother"), "Child": ("Son", "Daughter"), "Partner": ("Husband", "Wife"),
             "Sibling": ("Brother", "Sister")}


def suggested_relation(relation, sender_gender=None):
    """What the person accepting probably calls the sender: the other side of the sender's relation,
    in the sender's gender when it is known ("Asha is my Wife" -> "Ravi is my Husband")."""
    other = _INVERSE.get(relation, relation)
    words = _GENDERED.get(other)
    if words and sender_gender in ("MALE", "FEMALE"):
        return words[0] if sender_gender == "MALE" else words[1]
    return other


def children_of(user_id):
    rows = query("""SELECT user_id, name, date_of_birth, gender, handover_expires FROM users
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


def links_of(user_id):
    """Every link of a person, from their side: the other person, both relations, and the state.
    direction: "linked", "sent" (waiting for the other person) or "received" (waiting for this person)."""
    rows = query("""SELECT l.link_id, l.from_user, l.to_user, l.from_relation, l.to_relation, l.status,
                           l.created_at, l.accepted_at, u.user_id AS other_id, u.name AS other_name, u.username AS other_username,
                           u.gender AS other_gender
                    FROM family_links l JOIN users u
                      ON u.user_id = CASE WHEN l.from_user = %s THEN l.to_user ELSE l.from_user END
                    WHERE l.from_user = %s OR l.to_user = %s ORDER BY l.created_at""", (user_id, user_id, user_id))
    for r in rows:
        mine = r["from_user"] == user_id
        r["relation"] = r["from_relation"] if mine else r["to_relation"]        # what the other person is to me
        r["their_relation"] = r["to_relation"] if mine else r["from_relation"]  # what I am to them
        r["direction"] = "linked" if r["status"] == "ACCEPTED" else ("sent" if mine else "received")
    return rows


def linked_summary(link):
    """A quick look at a linked person: how many latest results are outside the range."""
    from app import latest_per_test, user_records
    person = query_one("SELECT user_id, date_of_birth, gender FROM users WHERE user_id = %s", (link["other_id"],))
    latest = latest_per_test(user_records(person))
    link["results"] = len(latest)
    link["outside"] = sum(1 for r in latest if r["status"] in ("LOW", "HIGH"))
    return link


def page(**extra):
    today = date.today()
    links = links_of(g.owner["user_id"])
    ctx = dict(children=children_of(g.owner["user_id"]), genders=GENDERS, acting=session.get("acting_for"), form={},
               error=None, code=None, adult_age=ADULT_AGE, max_dob=today.isoformat(),
               min_dob=date(today.year - ADULT_AGE, 1, 1).isoformat(), relations=RELATIONS,
               linked=[linked_summary(x) for x in links if x["direction"] == "linked"],
               received=[dict(x, suggest=suggested_relation(x["their_relation"], (x["other_gender"] or "").upper()))
                         for x in links if x["direction"] == "received"],
               sent=[x for x in links if x["direction"] == "sent"], link_form={}, link_error=None)
    ctx.update(extra)
    return render_template("family.html", **ctx)


def own_link(link_id, states=("ACCEPTED",)):
    """A link this person is part of, or 404: another person's link looks the same as no link."""
    uid = g.owner["user_id"]
    for x in links_of(uid):
        if x["link_id"] == link_id and x["status"] in states:
            return x
    abort(404)


@bp.route("/family")
@login_required
def family():
    return page()


@bp.route("/family/link", methods=["POST"])
@login_required
def link_action():
    """Send, accept, decline, cancel or remove a link between two accounts."""
    owner = g.owner
    uid = owner["user_id"]
    f = request.form
    action = f.get("action")
    now = datetime.now().replace(microsecond=0)
    if owner["managed_by"]:
        abort(403)
    if action == "send":
        username = f.get("username", "").strip()
        relation = f.get("relation", "")
        error = rate_limited("link") or (None if username else "Write the username of the person you want to link with.") \
            or (None if relation in RELATIONS else "Choose how this person is related to you.") \
            or (None if f.get("consent") == "yes" else "Tick the box to agree that this person will see your record once they accept.")
        other = None
        if not error:
            note_rate("link")
            other = query_one("SELECT user_id, name, managed_by FROM users WHERE username = %s", (username,))
            if other is None or other["managed_by"]:
                error = "No account has that username. Check it with the person: it is on their Profile page."
            elif other["user_id"] == uid:
                error = "That is your own username."
            elif query_one("""SELECT 1 AS x FROM family_links WHERE (from_user = %s AND to_user = %s)
                              OR (from_user = %s AND to_user = %s)""", (uid, other["user_id"], other["user_id"], uid)):
                error = "You are already linked with this person, or a request is waiting. See below."
            elif len(links_of(uid)) >= MAX_LINKS:
                error = f"At most {MAX_LINKS} linked accounts and requests."
        if error:
            return page(link_form=f, link_error=error), 400
        insert("""INSERT INTO family_links (from_user, to_user, from_relation, status, created_at)
                  VALUES (%s, %s, %s, 'PENDING', %s)""", (uid, other["user_id"], relation, now))
        commit()
        flash(f"Request sent to @{username}. Nothing is shared until they accept it.", "success")
    elif action == "accept":
        link = own_link(f.get("id", type=int), ("PENDING",))
        relation = f.get("relation", "")
        if link["direction"] != "received":
            abort(404)
        if relation not in RELATIONS or f.get("consent") != "yes":
            flash("Choose how this person is related to you, and tick the box to agree, to accept.", "error")
            return redirect(url_for("fam.family") + "#requests")
        execute("""UPDATE family_links SET status = 'ACCEPTED', to_relation = %s, accepted_at = %s
                   WHERE link_id = %s AND to_user = %s AND status = 'PENDING'""", (relation, now, link["link_id"], uid))
        commit()
        flash(f"You and {link['other_name']} are now linked: you can each see the other's record.", "success")
    elif action in ("decline", "cancel", "remove"):
        link = own_link(f.get("id", type=int), ("PENDING", "ACCEPTED"))
        wanted = {"decline": "received", "cancel": "sent", "remove": "linked"}[action]
        if link["direction"] != wanted:
            abort(404)
        execute("DELETE FROM family_links WHERE link_id = %s AND (from_user = %s OR to_user = %s)", (link["link_id"], uid, uid))
        commit()
        flash({"decline": "Request declined. Nothing was shared.", "cancel": "Request cancelled.",
               "remove": f"You and {link['other_name']} are no longer linked. Neither of you can see the other's record now."}[action], "info")
    else:
        abort(400)
    return redirect(url_for("fam.family") + "#linked")


@bp.route("/family/linked/<int:link_id>")
@login_required
def linked_view(link_id):
    """A linked person's record, read-only, in the doctor's report layout."""
    from sharing import patient_row, report_data
    link = own_link(link_id)
    person = patient_row(link["other_id"])
    return render_template("family_view.html", patient=person, d=report_data(person), link=link, link_id=link_id,
                           age=calc_age(person["date_of_birth"], date.today()), made=date.today())


@bp.route("/family/linked/<int:link_id>/doc/<int:doc_id>")
@login_required
def linked_document(link_id, doc_id):
    import documents as D
    link = own_link(link_id)
    return D.file_response(doc_id, link["other_id"])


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
                 f"Family profiles are for children under {ADULT_AGE}. An adult makes their own account.")
             or (None if gender in GENDERS else "Please choose a gender.")
             or (None if f.get("consent") == "yes" else "Tick the box to give your consent as the parent or legal guardian."))
    if not error and len(children_of(owner["user_id"])) >= MAX_CHILDREN:
        error = f"At most {MAX_CHILDREN} children's profiles per account."
    if error:
        return page(form=f, error=error), 400
    for _ in range(20):
        username = "child-" + secrets.token_hex(6)
        if not query_one("SELECT 1 AS x FROM users WHERE username = %s", (username,)):
            break
    cid = insert("""INSERT INTO users (username, password_hash, name, date_of_birth, gender, activity_level, managed_by, notice_version)
                    VALUES (%s, %s, %s, %s, %s, 'Moderate', %s, %s)""",
                 (username, generate_password_hash(secrets.token_urlsafe(32)),     # a password no one knows: it can't sign in
                  name, dob, gender, owner["user_id"], P.NOTICE_VERSION))
    record_consent(cid, "ACCOUNT", "GIVEN", given_by=owner["user_id"])
    commit()
    session["acting_for"] = cid
    flash(f"{name}'s profile is ready. You are now looking after {name}'s record; "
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
    return page(code={"name": child["name"], "code": code, "days": HANDOVER_DAYS, "url": url_for("fam.claim", _external=True)})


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
            execute("""UPDATE users SET username = %s, password_hash = %s, recovery_hash = %s, managed_by = NULL,
                              handover_hash = NULL, handover_expires = NULL, notice_version = %s WHERE user_id = %s""",
                    (username, generate_password_hash(password), generate_password_hash(normalise_code(code)),
                     P.NOTICE_VERSION, child["user_id"]))
            record_consent(child["user_id"], "ACCOUNT", "GIVEN")
            commit()
            session.clear()
            flash(f"Welcome, {child['name']}: the profile is yours now. Save your recovery code, then log in. "
                  "Your parent no longer sees your record.", "success")
            return show_recovery_code(code, username)
    return render_template("claim.html", error=error, form=f)
