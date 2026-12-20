"""Privacy rules for India's Digital Personal Data Protection Act 2023 and the DPDP Rules 2025
(version 4.1). The values that the pages, the database code and the operator commands share.

This is how the app puts the law into practice; it is not legal advice. Check the current
Act and Rules with a lawyer before real patients use the app.

No Flask and no database here (like logic.py), so it is easy to test.
"""
import hashlib
import hmac
import secrets
from datetime import timedelta

# Raise NOTICE_VERSION whenever the privacy notice changes in a way people should know about:
# everyone then sees the new notice once, and their agreement is recorded again.
NOTICE_VERSION = 2
NOTICE_DATE = "7 December 2026"
NOTICE_CHANGES = ("Version 2 adds: children's profiles kept by a parent and handed over at 18, records you can mark "
                  "private, documents you upload (stored encrypted), and read-only links you can share with a doctor or carer.")

# The hospital terms an admin accepts for their hospital before staff can use MediLocker.
TERMS_VERSION = 1

PURPOSES = {
    "ACCOUNT": "Keeping your health record and showing you your results",
    "MEDILOCKER": "Letting hospitals you approve open your record (MediLocker)",
    "REMINDERS": "Emailing you check-up reminders",
}

LOG_RETENTION_DAYS = 365        # access logs are kept at least one year (DPDP Rules 2025)
SHORT_RETENTION_DAYS = 2        # rate-limit and lookup records: only needed for a short while
GRIEVANCE_REPLY_DAYS = 90       # the longest a grievance may wait for an answer
BREACH_BOARD_HOURS = 72         # report a personal data breach to the Data Protection Board within this

GRIEVANCE_CATEGORIES = {
    "ACCESS": "I want a copy of my data",
    "CORRECTION": "Something about me is wrong",
    "ERASURE": "Delete my data",
    "CONSENT": "Consent or withdrawing consent",
    "MEDILOCKER": "A hospital's access to my record",
    "SECURITY": "I think my account or data was misused",
    "OTHER": "Something else",
}
GRIEVANCE_MIN, GRIEVANCE_MAX = 20, 2000
REF_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_grievance_ref():
    """G-XXXXXXXX: easy to read out on the phone (no 0/O or 1/I)."""
    return "G-" + "".join(secrets.choice(REF_ALPHABET) for _ in range(8))


def reply_due(created_at):
    return (created_at + timedelta(days=GRIEVANCE_REPLY_DAYS)).date()


def retention_cutoff(now, days=LOG_RETENTION_DAYS):
    """Rows older than this may be deleted."""
    return now - timedelta(days=days)


def subject_hash(user_id, secret):
    """Stands in for a deleted account in the kept access log: the same account always gives the
    same value (so the log stays consistent), but without the secret it can't be traced back."""
    return hmac.new(secret.encode(), f"subject:{user_id}".encode(), hashlib.sha256).hexdigest()


def needs_notice(user_version):
    return (user_version or 0) < NOTICE_VERSION


def check_grievance(category, text):
    if category not in GRIEVANCE_CATEGORIES:
        return "Choose what your grievance is about."
    n = len((text or "").strip())
    if n < GRIEVANCE_MIN:
        return f"Please describe the problem in at least {GRIEVANCE_MIN} characters."
    if n > GRIEVANCE_MAX:
        return f"Please keep it under {GRIEVANCE_MAX} characters."
    return None


def latest_consents(rows):
    """{purpose: last row} from consent_records rows in time order: is each consent on or off now?"""
    out = {}
    for r in rows:
        out[r["purpose"]] = r
    return {p: (out[p]["action"] == "GIVEN") if p in out else None for p in PURPOSES}


def grievance_email(ref, category, name, text, due):
    return (f"Grievance {ref}: {GRIEVANCE_CATEGORIES.get(category, category)}",
            "\n".join([f"A grievance was filed in MediLocker by {name}.", "",
                       f"Reference: {ref}", f"About: {GRIEVANCE_CATEGORIES.get(category, category)}",
                       f"Reply by: {due:%d %b %Y} (at the latest)", "", text, "",
                       "Answer it with:  python grievances.py reply " + ref + ' "your answer"', ""]))
