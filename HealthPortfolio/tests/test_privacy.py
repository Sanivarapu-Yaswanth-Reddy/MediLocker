"""Tests for privacy.py (DPDP Act rules). No database needed.

Run from the project folder:   python -m unittest discover tests -v
"""
import os
import sys
import unittest
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import privacy as P  # noqa: E402

NOW = datetime(2026, 12, 7, 10, 0)


class Privacy(unittest.TestCase):
    def test_notice_versions(self):
        self.assertTrue(P.needs_notice(0))
        self.assertTrue(P.needs_notice(None))
        self.assertTrue(P.needs_notice(P.NOTICE_VERSION - 1))
        self.assertFalse(P.needs_notice(P.NOTICE_VERSION))

    def test_retention_and_reply_dates(self):
        self.assertEqual(P.retention_cutoff(NOW), datetime(2025, 12, 7, 10, 0))
        self.assertEqual(P.retention_cutoff(NOW, 2), datetime(2026, 12, 5, 10, 0))
        self.assertEqual(P.reply_due(NOW), date(2027, 3, 7))
        self.assertGreaterEqual(P.LOG_RETENTION_DAYS, 365)

    def test_subject_hash_is_stable_but_keyed(self):
        a = P.subject_hash(7, "secret")
        self.assertEqual(a, P.subject_hash(7, "secret"))
        self.assertNotEqual(a, P.subject_hash(8, "secret"))
        self.assertNotEqual(a, P.subject_hash(7, "other"))
        self.assertEqual(len(a), 64)

    def test_grievance_reference_and_checks(self):
        ref = P.new_grievance_ref()
        self.assertRegex(ref, r"^G-[A-HJ-NP-Z2-9]{8}$")
        self.assertEqual(len(ref), 10)
        self.assertIsNone(P.check_grievance("ACCESS", "Please send me a copy of all my data."))
        self.assertIn("Choose", P.check_grievance("NOPE", "x" * 30))
        self.assertIn("at least", P.check_grievance("ACCESS", "too short"))
        self.assertIn("under", P.check_grievance("ACCESS", "x" * (P.GRIEVANCE_MAX + 1)))

    def test_latest_consents(self):
        rows = [{"purpose": "ACCOUNT", "action": "GIVEN"}, {"purpose": "MEDILOCKER", "action": "GIVEN"},
                {"purpose": "MEDILOCKER", "action": "WITHDRAWN"}]
        self.assertEqual(P.latest_consents(rows), {"ACCOUNT": True, "MEDILOCKER": False, "REMINDERS": None})

    def test_grievance_email(self):
        subject, body = P.grievance_email("G-ABCDEFGH", "ERASURE", "Tara", "Please delete everything.", date(2027, 3, 7))
        self.assertIn("G-ABCDEFGH", subject)
        self.assertIn("Delete my data", subject)
        self.assertIn("07 Mar 2027", body)
        self.assertIn("grievances.py reply G-ABCDEFGH", body)


if __name__ == "__main__":
    unittest.main()
