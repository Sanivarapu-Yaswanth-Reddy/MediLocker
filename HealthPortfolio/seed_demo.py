"""Create two fictional demo accounts with a year of realistic results.

Run from the project folder:   python seed_demo.py

Running it again deletes and recreates ONLY the two demo accounts
(demo_asha and demo_ravi). No other account is touched.
Results go through the same code as the web form, so statuses and alerts
are exactly what a real user would get.
"""
import random
from datetime import date, datetime, timedelta
from decimal import Decimal

from werkzeug.security import generate_password_hash

import locker_logic as L
import privacy as P
from app import app, assign_locker_id, new_recovery_code, normalise_code, record_consent, store_result, tests_by_id
from db import commit, execute, insert, query, query_one
from fieldcrypt import blind, enc

DEMO_PASSWORD = "Demo1234"   # fictional demo accounts only

today = date.today()


def months_ago(n, day_shift=0):
    return today - timedelta(days=round(n * 30.4) + day_shift)


DEMO_USERS = [
    {
        "username": "demo_asha", "name": "Asha (demo)", "dob": date(today.year - 34, 4, 12),
        "gender": "FEMALE", "height": Decimal("162"), "weight": Decimal("58.5"), "activity": "Light",
        # test_id: [(months ago, value), ...]
        "results": {
            22: [(11, 12), (8, 18), (5, 26), (1, 31)],          # Vitamin D: low, improving
            7: [(11, 11.2), (5, 11.9), (1, 12.6)],              # Hemoglobin: low, then normal
            27: [(11, 9), (5, 14), (1, 22)],                    # Ferritin
            20: [(11, 210), (1, 260)],                          # B12
            5: [(11, 88), (1, 91)],                             # Fasting glucose
            3: [(6, 112), (3, 116), (0, 114)],                  # Systolic
            4: [(6, 72), (3, 75), (0, 74)],                     # Diastolic
            2: [(6, 74), (3, 70), (0, 68)],                     # Heart rate
            29: [(1, 4.1)], 28: [(1, 139)], 25: [(1, 9.4)],
            32: [(1, 176)], 33: [(1, 58)], 34: [(1, 96)], 35: [(1, 110)],
            46: [(11, 3.1), (1, 2.6)], 47: [(1, 1.2)],          # Thyroid: normal
        },
        "smoking": "NEVER", "blood_group": "B+",
        "allergies": [("Peanuts", "Swelling of the lips and hives", "MODERATE")],
        "conditions": [("Iron deficiency anaemia", 11, False, "Treated with iron tablets")],
        "medications": [("Vitamin D3", "60,000 IU", "once a week", "SUPPLEMENT", "Vitamin D deficiency", 11, None),
                        ("Ferrous sulphate", "200 mg", "once a day", "MEDICINE", "Anaemia", 11, 5)],
        "checkups": [("dental", 7), ("cervical", 26), ("tetanus", 50)],
        "weights": (59.6, 58.5), "waist": 76,
    },
    {
        "username": "demo_ravi", "name": "Ravi (demo)", "dob": date(today.year - 58, 9, 3),
        "gender": "MALE", "height": Decimal("174"), "weight": Decimal("86"), "activity": "Sedentary",
        "results": {
            34: [(12, 168), (8, 152), (4, 138), (0, 124)],      # LDL: high, coming down
            32: [(12, 245), (8, 228), (4, 214), (0, 201)],      # Total cholesterol
            33: [(12, 36), (4, 39), (0, 41)],                   # HDL
            35: [(12, 210), (4, 182), (0, 158)],                # Triglycerides
            6: [(12, 6.1), (6, 6.0), (0, 5.8)],                 # HbA1c
            5: [(12, 112), (6, 106), (0, 103)],                 # Fasting glucose
            3: [(9, 146), (6, 141), (3, 136), (0, 131)],        # Systolic
            4: [(9, 94), (6, 90), (3, 86), (0, 83)],            # Diastolic
            1: [(0, 36.8)], 7: [(0, 14.9)], 9: [(0, 7200)], 10: [(0, 238000)],
            22: [(0, 24)], 28: [(0, 141)], 29: [(0, 4.6)], 18: [(0, 0.5)],
            36: [(12, 1.02), (0, 1.08)],                        # Creatinine
            39: [(12, 22), (0, 34)],                            # Urine albumin: newly high
            40: [(0, 7.6)],                                     # Uric acid: high
            41: [(4, 62), (0, 49)], 42: [(0, 38)],              # Liver enzymes
        },
        "smoking": "FORMER", "blood_group": "O+",
        "allergies": [("Penicillin", "Rash all over the body", "SEVERE")],
        "conditions": [("High blood pressure", 30, True, None), ("Prediabetes", 14, True, "Diet and walking")],
        "medications": [("Amlodipine", "5 mg", "once a day", "MEDICINE", "Blood pressure", 9, None),
                        ("Atorvastatin", "10 mg", "once a day at night", "MEDICINE", "Cholesterol", 10, None)],
        "checkups": [("dental", 15), ("eyes", 30)],
        "weights": (88.4, 86), "waist": 101,
    },
]


def delete_user(username):
    row = query_one("SELECT user_id FROM users WHERE username = %s", (username,))
    if row:
        uid = row["user_id"]
        execute("UPDATE access_requests SET decided_by_user_id = NULL WHERE decided_by_user_id = %s", (uid,))
        for table in ("access_log", "visit_records", "reported_history", "access_requests"):
            execute(f"DELETE FROM {table} WHERE patient_id = %s", (uid,))
        execute("UPDATE users SET nominee_link_id = NULL WHERE nominee_link_id IN "
                "(SELECT link_id FROM guardian_links WHERE patient_id = %s OR guardian_user_id = %s)", (uid, uid))
        execute("DELETE FROM guardian_links WHERE patient_id = %s OR guardian_user_id = %s", (uid, uid))
        execute("UPDATE grievances SET user_id = NULL WHERE user_id = %s", (uid,))
        for table in ("health_alerts", "health_records", "lifestyle_records", "conditions", "allergies",
                      "medications", "checkups_done", "consent_records", "user_devices", "users"):
            execute(f"DELETE FROM {table} WHERE user_id = %s", (uid,))
        commit()


def seed_lifestyle(uid, rng, sleep_base, steps_base, weight=None, waist=None):
    """45 days of logs. weight is (first, last): weighed about once a week, drifting from first to last."""
    for d in range(45, -1, -1):
        day = today - timedelta(days=d)
        weigh = weight and (d % 7 == 0)
        if rng.random() < 0.15 and not weigh:   # some days are not logged, like real life
            continue
        w = Decimal(str(round(weight[1] + (weight[0] - weight[1]) * d / 45, 1))) if weigh else None
        insert("""INSERT INTO lifestyle_records
                  (user_id, record_date, sleep_hours, exercise_minutes, water_liters, steps,
                   weight_kg, waist_cm, cigarettes, alcohol_drinks, notes)
                  VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
               (uid, day,
                Decimal(str(round(rng.gauss(sleep_base, 0.7) * 4) / 4)).max(Decimal(3)),
                max(0, int(rng.gauss(28, 15))) if rng.random() > 0.1 else None,
                Decimal(str(round(rng.uniform(1.4, 3.0), 1))),
                max(500, int(rng.gauss(steps_base, 2200))),
                w, waist if (weigh and d == 0) else None,
                0 if weigh else None,
                Decimal(rng.choice([0, 0, 0, 1, 2])) if day.weekday() >= 5 else None,
                "Weekend walk" if day.weekday() == 6 and rng.random() < 0.5 else None))
    commit()


DEMO_HOSPITAL = "DEMOCITY"
# Demo staff share this authenticator secret (version 4.1: staff need two-step sign-in). Add it to an
# authenticator app as "City Care demo", or print the current code with:  python ../dev/demo_code.py
# It is public, like the demo password: never give a real account a secret from source code.
DEMO_TOTP_SECRET = "DEMOCITYDEMOCITYDEMOCITYDEMOCITY"
DEMO_STAFF = [("demo_doctor", "Arjun Rao", "DOCTOR", "KMC-104522"), ("demo_nurse", "Priya Nair", "NURSE", None),
              ("demo_desk", "Sanjay Kumar", "DESK", None)]


def seed_medilocker(users):
    """A demo hospital with four staff, Asha as guardian of her father Ravi, and one past visit of Ravi's."""
    from medilocker import create_hospital
    old = query_one("SELECT hospital_id FROM hospitals WHERE hospital_code = %s", (DEMO_HOSPITAL,))
    if old:
        hid = old["hospital_id"]
        for table in ("access_log", "visit_records", "reported_history", "access_requests"):
            execute(f"DELETE FROM {table} WHERE hospital_id = %s", (hid,))
        execute("DELETE FROM lookup_attempts WHERE staff_id IN (SELECT staff_id FROM staff WHERE hospital_id = %s)", (hid,))
        execute("DELETE FROM hospital_terms WHERE hospital_id = %s", (hid,))
        execute("DELETE FROM staff WHERE hospital_id = %s", (hid,))
        execute("DELETE FROM hospitals WHERE hospital_id = %s", (hid,))
    hid, code, _ = create_hospital("City Care Hospital (demo)", "Bengaluru", "demo_admin", "Meera Iyer",
                                   code=DEMO_HOSPITAL, admin_password=DEMO_PASSWORD)
    staff = {}
    for username, name, role, reg in DEMO_STAFF:
        staff[username] = insert("""INSERT INTO staff (hospital_id, username, name, role, registration_no, password_hash,
                                                       must_change_password) VALUES (%s, %s, %s, %s, %s, %s, FALSE)""",
                                 (hid, username, name, role, reg, generate_password_hash(DEMO_PASSWORD)))
    execute("UPDATE staff SET totp_secret = %s WHERE hospital_id = %s", (enc(DEMO_TOTP_SECRET), hid))
    insert("INSERT INTO hospital_terms (hospital_id, staff_id, terms_version, accepted_at) VALUES (%s, %s, %s, %s)",
           (hid, staff["demo_admin"] if "demo_admin" in staff else query_one(
               "SELECT staff_id FROM staff WHERE hospital_id = %s AND username = 'demo_admin'", (hid,))["staff_id"],
            P.TERMS_VERSION, datetime.now().replace(microsecond=0)))
    asha, ravi = users["demo_asha"], users["demo_ravi"]
    insert("""INSERT INTO guardian_links (patient_id, guardian_user_id, relationship, status, created_at)
              VALUES (%s, %s, 'Daughter', 'ACTIVE', %s)""", (ravi, asha, datetime.now().replace(microsecond=0)))

    # three months ago: Ravi approved a 24-hour request for a blood pressure review
    asked = datetime.combine(months_ago(3), datetime.min.time()).replace(hour=10, minute=5)
    t = lambda minutes: asked + timedelta(minutes=minutes)
    rid = insert("""INSERT INTO access_requests (patient_id, hospital_id, staff_id, purpose, purpose_note, scopes, hours,
                                                 status, decided_by_user_id, decided_via, created_at, decided_at, expires_at)
                    VALUES (%s, %s, %s, 'followup', %s, 'summary,labs,history', 24,
                            'APPROVED', %s, 'APP', %s, %s, %s)""",
                 (ravi, hid, staff["demo_desk"], enc("Blood pressure review"), ravi, asked, t(2), t(2) + timedelta(hours=24)))
    for minutes, who, section in ((6, "demo_nurse", "summary"), (9, "demo_doctor", "summary"), (10, "demo_doctor", "labs"),
                                  (12, "demo_nurse", "write:history"), (14, "demo_doctor", "verify"), (20, "demo_doctor", "write:visit")):
        insert("""INSERT INTO access_log (request_id, staff_id, patient_id, hospital_id, section, at)
                  VALUES (%s, %s, %s, %s, %s, %s)""", (rid, staff[who], ravi, hid, section, t(minutes)))
    insert("""INSERT INTO reported_history (patient_id, hospital_id, staff_id, request_id, reporter_type, reporter_name,
                                            relationship, category, text, verified_by_staff_id, verified_at, created_at)
              VALUES (%s, %s, %s, %s, 'GUARDIAN', %s, 'Daughter', 'family', %s, %s, %s, %s)""",
           (ravi, hid, staff["demo_nurse"], rid, enc("Asha (demo)"), enc("His elder brother had a heart attack at 55."),
            staff["demo_doctor"], t(14), t(12)))
    visit = {"patient_id": ravi, "hospital_id": hid, "staff_id": staff["demo_doctor"], "visit_date": months_ago(3),
             "diagnosis": "Hypertension, stage 1: review", "treatment": "Continue Amlodipine 5 mg once a day. Less salt, walk 30 minutes daily.",
             "notes": "BP 138/88 in clinic. Lipids high: Atorvastatin 10 mg started.", "follow_up": months_ago(0, -14),
             "icd10_code": "I10"}
    insert("""INSERT INTO visit_records (patient_id, hospital_id, staff_id, request_id, visit_date, diagnosis, icd10_code, treatment,
                                         notes, follow_up, seal, created_at)
              VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
           (ravi, hid, staff["demo_doctor"], rid, visit["visit_date"], enc(visit["diagnosis"]), visit["icd10_code"], enc(visit["treatment"]),
            enc(visit["notes"]), visit["follow_up"], L.seal(visit, app.secret_key), t(20)))
    commit()
    return code


def seed_record(uid, u):
    """Allergies, conditions, medicines and check-ups. Numbers are months ago."""
    for substance, reaction, sev in u["allergies"]:
        insert("INSERT INTO allergies (user_id, substance, substance_key, reaction, severity) VALUES (%s, %s, %s, %s, %s)",
               (uid, enc(substance), blind(substance), enc(reaction), sev))
    codes = {"High blood pressure": "I10", "Prediabetes": "R73.0", "Iron deficiency anaemia": "D50.9"}   # WHO ICD-10 (4.2)
    for name, since, active, notes in u["conditions"]:
        insert("INSERT INTO conditions (user_id, name, diagnosed_on, is_active, notes, icd10_code) VALUES (%s, %s, %s, %s, %s, %s)",
               (uid, enc(name), months_ago(since), active, enc(notes), codes.get(name)))
    for name, dose, often, kind, reason, start, stop in u["medications"]:
        insert("""INSERT INTO medications (user_id, name, dose, how_often, kind, reason, start_date, end_date)
                  VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
               (uid, enc(name), enc(dose), enc(often), kind, enc(reason), months_ago(start),
                months_ago(stop) if stop is not None else None))
    for key, ago in u["checkups"]:
        insert("INSERT INTO checkups_done (user_id, check_key, done_on, notes) VALUES (%s, %s, %s, %s)",
               (uid, key, months_ago(ago), enc("All normal")))
    execute("UPDATE users SET smoking_status = %s, blood_group = %s WHERE user_id = %s",
            (u["smoking"], u["blood_group"], uid))
    commit()


def main():
    rng = random.Random(42)
    created = {}
    with app.test_request_context():
        tests = tests_by_id()
        for u in DEMO_USERS:
            delete_user(u["username"])
            code = new_recovery_code()
            uid = insert("""INSERT INTO users (username, password_hash, recovery_hash, name, date_of_birth,
                                               gender, height_cm, weight_kg, activity_level)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                         (u["username"], generate_password_hash(DEMO_PASSWORD),
                          generate_password_hash(normalise_code(code)), u["name"], u["dob"],
                          u["gender"], u["height"], u["weight"], u["activity"]))
            assign_locker_id(uid)
            # the demo people agreed to the privacy notice when they "registered" (version 4.1)
            record_consent(uid, "ACCOUNT", "GIVEN")
            record_consent(uid, "MEDILOCKER", "GIVEN")
            execute("UPDATE users SET notice_version = %s WHERE user_id = %s", (P.NOTICE_VERSION, uid))
            commit()

            # record first, then results oldest first, the way a real person would add them
            seed_record(uid, u)
            user = query_one("SELECT * FROM users WHERE user_id = %s", (uid,))
            entries = sorted(((m, tid, v) for tid, pts in u["results"].items() for m, v in pts),
                             key=lambda e: -e[0])
            for m, tid, v in entries:
                store_result(user, {"test": tests[tid], "value": Decimal(str(v)).quantize(Decimal("0.001")),
                                    "test_date": months_ago(m, rng.randint(0, 3)), "remarks": None})
            seed_lifestyle(uid, rng, 7.2 if u["gender"] == "FEMALE" else 6.4,
                           8200 if u["gender"] == "FEMALE" else 5200, u["weights"], Decimal(u["waist"]))
            created[u["username"]] = uid
            locker = query_one("SELECT locker_id FROM users WHERE user_id = %s", (uid,))["locker_id"]
            print(f"Created {u['username']} / {DEMO_PASSWORD}   recovery code: {code}   MediLocker {L.format_locker(locker)}")
        hcode = seed_medilocker(created)
        print(f"Demo hospital: code {hcode}, staff demo_admin / demo_doctor / demo_nurse / demo_desk, password {DEMO_PASSWORD}")
        print(f"  Staff sign-in codes: authenticator secret {DEMO_TOTP_SECRET} (demo only), or run  python dev/demo_code.py")
    print("Done. Log in at http://127.0.0.1:5000 (hospital staff: /hospital/login)")


if __name__ == "__main__":
    main()
