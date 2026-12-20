"""MediLocker rules that need no Flask and no database (tested in tests/test_locker_logic.py).

- MediLocker numbers: 12 digits, the last one a Verhoeff check digit (the scheme Aadhaar uses),
  so a single mistyped digit or two swapped neighbours is always caught at the hospital desk.
- Hospital Codes, the purposes, sections and durations of an access request, staff roles.
- The state of a request at a given moment (pending, active, expired...).
- Seals: an HMAC over a hospital's visit record, so a later change in the database shows.
"""
import hashlib
import hmac
import json
import re
import secrets
from datetime import timedelta

# ---------------------------------------------------------------- MediLocker numbers (Verhoeff)

_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
      [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
      [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
      [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
      [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
      [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]
_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]
LOCKER_LEN = 12


def verhoeff_digit(digits):
    """The check digit to append to a string of digits."""
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def verhoeff_ok(digits):
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def new_locker_id():
    """A random 12-digit MediLocker number (never starting with 0)."""
    body = str(secrets.randbelow(9) + 1) + "".join(str(secrets.randbelow(10)) for _ in range(LOCKER_LEN - 2))
    return body + verhoeff_digit(body)


def clean_locker(text):
    """(12 digits, None) or (None, error). Spaces and dashes are ignored."""
    digits = re.sub(r"[\s\-]", "", text or "")
    if not digits:
        return None, "Type the patient's MediLocker number."
    if not digits.isdigit() or not digits.isascii():
        return None, "A MediLocker number has only digits."
    if len(digits) != LOCKER_LEN:
        return None, f"A MediLocker number has {LOCKER_LEN} digits; this one has {len(digits)}."
    if not verhoeff_ok(digits):
        return None, "That number has a typing mistake (the check digit does not match). Please check it."
    return digits, None


def format_locker(digits):
    """'482109375520' -> '4821 0937 5520'."""
    return " ".join(digits[i:i + 4] for i in range(0, len(digits or ""), 4))


def clean_abha(text):
    """(14 digits or None, error). An empty value means 'remove'. The format is checked, not the number:
    only ABDM can confirm an ABHA number belongs to someone."""
    digits = re.sub(r"[\s\-]", "", text or "")
    if not digits:
        return None, None
    if not (digits.isdigit() and digits.isascii() and len(digits) == 14):
        return None, "An ABHA number has 14 digits, for example 91-1234-5678-9012."
    return digits, None


def format_abha(digits):
    return f"{digits[:2]}-{digits[2:6]}-{digits[6:10]}-{digits[10:]}" if digits else ""

# ---------------------------------------------------------------- hospitals and staff

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no 0/O or 1/I/L to mix up when read aloud


def new_hospital_code():
    return "H" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(7))


def clean_code(text):
    return re.sub(r"[^A-Z0-9]", "", (text or "").upper())[:12]


def new_temp_password():
    """A temporary staff password: 12 easy-to-read characters with a digit and a letter."""
    while True:
        pw = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(12))
        if any(c.isdigit() for c in pw) and any(c.isalpha() for c in pw):
            return pw


ROLES = {"ADMIN": "Hospital admin", "DOCTOR": "Doctor", "NURSE": "Nurse", "DESK": "Front desk"}
VIEW_ROLES = ("DOCTOR", "NURSE")          # may open a patient's record during an approved access
HISTORY_ROLES = ("DOCTOR", "NURSE")       # may write down what the patient or guardian says
VISIT_ROLES = ("DOCTOR",)                 # may add and sign a visit record, and verify history
EMERGENCY_ROLES = ("DOCTOR",)             # may start break-glass access
CONFIRM_ROLES = ("DOCTOR", "NURSE", "ADMIN")   # may be the second person for break-glass


def staff_title(name, role):
    return f"Dr. {name}" if role == "DOCTOR" and not name.lower().startswith("dr") else name

# ---------------------------------------------------------------- access requests

PURPOSES = {"consultation": "Consultation", "emergency": "Emergency care", "admission": "Admission",
            "lab": "Lab test", "followup": "Follow-up visit", "other": "Other"}
SECTIONS = {
    "summary": "Emergency summary (blood group, allergies, conditions, medicines, contacts)",
    "labs": "Lab results",
    "history": "Conditions and medicines history",
    "lifestyle": "Lifestyle log (last 30 days)",
    "visits": "Hospital visit records and reported history",
    "documents": "Documents (prescriptions, discharge papers, scans)",
}
PRIVATE_SCOPE = "sensitive"     # added to a request's scopes when the patient also shows records marked private
SHORT_SECTIONS = {"summary": "emergency summary", "labs": "lab results", "history": "conditions and medicines history",
                  "lifestyle": "lifestyle log", "visits": "hospital records", "documents": "documents"}
DURATIONS = {2: "2 hours", 24: "24 hours", 168: "7 days"}
PENDING_MINUTES = 15          # a request not answered by then expires
CODE_TRIES = 5                # wrong codes before a request is blocked
EMERGENCY_HOURS = 4
MIN_REASON = 20               # characters of written reason for break-glass
LOOKUP_WINDOW_MINUTES, LOOKUP_MAX_MISSES, LOOKUP_BLOCK_MINUTES = 10, 10, 15
REQUESTS_PER_HOUR = 30
WATCH_PATIENTS_PER_DAY = 20       # more different patients in a day than this: shown to the admin
WATCH_EMERGENCIES_PER_WEEK = 2    # more emergency accesses (started or confirmed) in a week than this
HISTORY_CATEGORIES = {"symptoms": "Current symptoms", "past": "Past illness or surgery", "medicines": "Medicines taken",
                      "allergies": "Allergies or reactions", "family": "Family history", "other": "Other"}
REPORTERS = {"PATIENT": "The patient", "GUARDIAN": "A guardian", "OTHER": "Someone else"}
RELATIONSHIPS = ("Son", "Daughter", "Spouse", "Parent", "Brother", "Sister", "Carer", "Friend", "Other")
MAX_GUARDIANS = 5


def parse_sections(chosen):
    """The chosen sections, always with the emergency summary first. Unknown names are dropped."""
    picked = [s for s in SECTIONS if s in set(chosen or []) and s != "summary"]
    return ["summary"] + picked


def sections_text(csv):
    parts = (csv or "").split(",")
    text = ", ".join(SHORT_SECTIONS[s] for s in parts if s in SHORT_SECTIONS)
    return text + (" (including private records)" if PRIVATE_SCOPE in parts else "")


def view_sections(csv):
    """The section tabs a request opens (without the private-records marker)."""
    return [s for s in (csv or "").split(",") if s in SECTIONS]


def request_state(row, now):
    """pending / active / expired / denied / revoked / blocked for an access_requests row."""
    status = row["status"]
    if status == "PENDING":
        return "expired" if now >= row["created_at"] + timedelta(minutes=PENDING_MINUTES) else "pending"
    if status == "APPROVED":
        return "active" if row["expires_at"] and now < row["expires_at"] else "expired"
    return status.lower()


def lookups_blocked(misses_in_window):
    return misses_in_window >= LOOKUP_MAX_MISSES


def mask_name(name):
    """'Ravi (demo)' -> 'R***'. Enough for the desk to check the person in front of them, no more."""
    first = (name or "?").strip()[:1].upper() or "?"
    return first + "***"


def new_otp():
    return f"{secrets.randbelow(10 ** 6):06d}"


def otp_hash(code, secret, request_id):
    return hmac.new(secret.encode(), f"{request_id}:{code}".encode(), hashlib.sha256).hexdigest()

# ---------------------------------------------------------------- seals on hospital records

SEALED_FIELDS = ("patient_id", "hospital_id", "staff_id", "visit_date", "diagnosis", "treatment", "notes", "follow_up")


def seal(record, secret):
    """HMAC-SHA256 over the fields of a visit record. Anyone changing a field in the database
    without the app's SECRET_KEY cannot make a matching seal."""
    fields = {k: (None if record.get(k) is None else str(record.get(k))) for k in SEALED_FIELDS}
    if record.get("icd10_code"):       # version 4.2: the diagnosis code is sealed too (older records have none)
        fields["icd10_code"] = str(record["icd10_code"])
    data = json.dumps(fields, sort_keys=True, ensure_ascii=False)
    return hmac.new(secret.encode(), data.encode(), hashlib.sha256).hexdigest()


def seal_ok(record, secret):
    return bool(record.get("seal")) and hmac.compare_digest(record["seal"], seal(record, secret))

# ---------------------------------------------------------------- emails


def code_email(first_name, hospital, purpose, sections, duration, code):
    return (f"MediLocker code {code} for {hospital}",
            "\n".join([f"Hello {first_name},", "",
                       f"{hospital} is asking to see your health record.",
                       f"Purpose: {purpose}", f"Sections: {sections}", f"For: {duration}", "",
                       f"If you agree, read this code to the hospital staff:  {code}", "",
                       f"The code works for {PENDING_MINUTES} minutes. You can also approve or refuse in the app,",
                       "on the MediLocker page. If you did not ask for this, do nothing: nothing is shared without you.", ""]))


def emergency_email(first_name, patient_name, hospital, when, is_guardian):
    whose = f"{patient_name}'s" if is_guardian else "your"
    return (f"MediLocker: emergency access by {hospital}",
            "\n".join([f"Hello {first_name},", "",
                       f"Doctors at {hospital} opened {whose} emergency summary (blood group, allergies, conditions,",
                       f"medicines) on {when}, without approval, because it was needed urgently.",
                       f"Two staff members confirmed it and gave a reason; the access ends after {EMERGENCY_HOURS} hours",
                       "and the hospital reviews every emergency access.", "",
                       "You can see who looked and when on the MediLocker page of the app.", ""]))
