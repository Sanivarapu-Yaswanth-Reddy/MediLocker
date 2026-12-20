"""Tests for locker_logic.py (MediLocker rules). No database needed.

Run from the project folder:   python -m unittest discover tests -v
"""
import os
import sys
import unittest
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import locker_logic as L  # noqa: E402

NOW = datetime(2026, 12, 6, 10, 0)


class LockerNumbers(unittest.TestCase):
    def test_textbook_verhoeff(self):
        self.assertEqual(L.verhoeff_digit("236"), "3")
        self.assertTrue(L.verhoeff_ok("2363"))
        self.assertFalse(L.verhoeff_ok("2364"))

    def test_new_numbers_are_valid(self):
        for _ in range(200):
            n = L.new_locker_id()
            self.assertEqual(len(n), 12)
            self.assertNotEqual(n[0], "0")
            self.assertTrue(L.verhoeff_ok(n))

    def test_every_typo_and_neighbour_swap_is_caught(self):
        for _ in range(100):
            n = L.new_locker_id()
            for pos in range(12):
                for d in "0123456789":
                    if d != n[pos]:
                        self.assertFalse(L.verhoeff_ok(n[:pos] + d + n[pos + 1:]))
            for pos in range(11):
                if n[pos] != n[pos + 1]:
                    self.assertFalse(L.verhoeff_ok(n[:pos] + n[pos + 1] + n[pos] + n[pos + 2:]))

    def test_clean_and_format(self):
        n = L.new_locker_id()
        self.assertEqual(L.clean_locker(L.format_locker(n)), (n, None))
        self.assertEqual(L.clean_locker(f" {n[:4]}-{n[4:8]}-{n[8:]} ")[0], n)
        self.assertIn("12 digits", L.clean_locker("1234")[1])
        self.assertIn("only digits", L.clean_locker("1234 5678 901A")[1])
        self.assertIn("typing mistake", L.clean_locker(n[:-1] + str((int(n[-1]) + 1) % 10))[1])
        self.assertIsNotNone(L.clean_locker("")[1])
        self.assertIsNotNone(L.clean_locker("١٢٣٤٥٦٧٨٩٠١٢")[1])        # non-ASCII digits
        self.assertEqual(L.format_locker("482109375520"), "4821 0937 5520")

    def test_abha(self):
        self.assertEqual(L.clean_abha("91-1234-5678-9012"), ("91123456789012", None))
        self.assertEqual(L.clean_abha(""), (None, None))
        self.assertIsNotNone(L.clean_abha("1234")[1])
        self.assertEqual(L.format_abha("91123456789012"), "91-1234-5678-9012")


class Hospitals(unittest.TestCase):
    def test_codes(self):
        for _ in range(50):
            c = L.new_hospital_code()
            self.assertTrue(c.startswith("H") and len(c) == 8)
            self.assertFalse(set(c[1:]) & set("01OIL"))
        self.assertEqual(L.clean_code(" hk7m-q2da "), "HK7MQ2DA")

    def test_temp_password(self):
        pw = L.new_temp_password()
        self.assertEqual(len(pw), 12)
        self.assertTrue(any(c.isdigit() for c in pw) and any(c.isalpha() for c in pw))

    def test_roles(self):
        self.assertNotIn("DESK", L.VIEW_ROLES)
        self.assertEqual(L.VISIT_ROLES, ("DOCTOR",))
        self.assertEqual(L.staff_title("Arjun Rao", "DOCTOR"), "Dr. Arjun Rao")
        self.assertEqual(L.staff_title("Dr. Rao", "DOCTOR"), "Dr. Rao")
        self.assertEqual(L.staff_title("Priya Nair", "NURSE"), "Priya Nair")


class Requests(unittest.TestCase):
    def test_summary_always_first(self):
        self.assertEqual(L.parse_sections(["labs", "evil", "summary", "visits"]), ["summary", "labs", "visits"])
        self.assertEqual(L.parse_sections([]), ["summary"])
        self.assertEqual(L.sections_text("summary,labs"), "emergency summary, lab results")

    def test_states(self):
        pending = {"status": "PENDING", "created_at": NOW, "expires_at": None}
        self.assertEqual(L.request_state(pending, NOW + timedelta(minutes=14, seconds=59)), "pending")
        self.assertEqual(L.request_state(pending, NOW + timedelta(minutes=15)), "expired")
        approved = {"status": "APPROVED", "created_at": NOW, "expires_at": NOW + timedelta(hours=2)}
        self.assertEqual(L.request_state(approved, NOW + timedelta(hours=1)), "active")
        self.assertEqual(L.request_state(approved, NOW + timedelta(hours=2)), "expired")
        for status in ("DENIED", "REVOKED", "BLOCKED"):
            self.assertEqual(L.request_state({"status": status, "created_at": NOW, "expires_at": None}, NOW), status.lower())

    def test_throttle_and_mask(self):
        self.assertFalse(L.lookups_blocked(L.LOOKUP_MAX_MISSES - 1))
        self.assertTrue(L.lookups_blocked(L.LOOKUP_MAX_MISSES))
        self.assertEqual(L.mask_name("Ravi (demo)"), "R***")
        self.assertEqual(L.mask_name(""), "?***")

    def test_codes(self):
        code = L.new_otp()
        self.assertTrue(code.isdigit() and len(code) == 6)
        h = L.otp_hash(code, "secret", 7)
        self.assertEqual(h, L.otp_hash(code, "secret", 7))
        self.assertNotEqual(h, L.otp_hash(code, "secret", 8))      # a code only works for its own request
        self.assertNotEqual(h, L.otp_hash(code, "other", 7))

    def test_emails_say_no_health_details(self):
        subject, body = L.code_email("Ravi", "City Care", "Consultation", "emergency summary", "24 hours", "123456")
        self.assertIn("123456", subject + body)
        _, body = L.emergency_email("Asha", "Ravi", "City Care", "6 Dec 2026 at 10:00", True)
        self.assertIn("Ravi's emergency summary", body)


class Seals(unittest.TestCase):
    rec = {"patient_id": 2, "hospital_id": 1, "staff_id": 3, "visit_date": date(2026, 12, 1), "diagnosis": "Flu",
           "treatment": "Rest", "notes": None, "follow_up": None}

    def test_seal_detects_any_change(self):
        rec = dict(self.rec, seal=L.seal(self.rec, "k"))
        self.assertTrue(L.seal_ok(rec, "k"))
        for field, value in (("diagnosis", "Cold"), ("treatment", "Rest!"), ("notes", ""), ("visit_date", date(2026, 12, 2)),
                             ("staff_id", 4), ("patient_id", 9), ("follow_up", date(2027, 1, 1))):
            self.assertFalse(L.seal_ok(dict(rec, **{field: value}), "k"), field)
        self.assertFalse(L.seal_ok(rec, "another-key"))
        self.assertFalse(L.seal_ok(dict(self.rec, seal=None), "k"))



class SealWithCode(unittest.TestCase):
    """Version 4.2 seals the ICD-10 code too, without breaking seals made before it existed."""
    REC = {"patient_id": 1, "hospital_id": 2, "staff_id": 3, "visit_date": date(2026, 9, 7), "diagnosis": "Hypertension review",
           "treatment": "Amlodipine", "notes": None, "follow_up": None}

    def test_old_records_keep_their_seal(self):
        old = L.seal(self.REC, "k")
        self.assertTrue(L.seal_ok(dict(self.REC, seal=old, icd10_code=None), "k"))

    def test_the_code_is_sealed(self):
        rec = dict(self.REC, icd10_code="I10")
        rec["seal"] = L.seal(rec, "k")
        self.assertTrue(L.seal_ok(rec, "k"))
        self.assertFalse(L.seal_ok(dict(rec, icd10_code="I15"), "k"))
        self.assertFalse(L.seal_ok(dict(rec, icd10_code=None), "k"))

if __name__ == "__main__":
    unittest.main()
