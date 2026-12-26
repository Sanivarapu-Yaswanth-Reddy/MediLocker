"""Tests for reminders.py and the email check in mailer.py. No database, no mail server.

Run from the project folder:   python -m unittest discover tests -v
"""
import os
import sys
import unittest
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import reminders  # noqa: E402
from mailer import valid_email  # noqa: E402

TODAY = date(2026, 12, 6)
NOW = datetime(2026, 12, 6, 9, 0)


class Digest(unittest.TestCase):
    def test_counts(self):
        meds = [{"end_date": TODAY + timedelta(days=3)}, {"end_date": TODAY + timedelta(days=30)},
                {"end_date": None}, {"end_date": TODAY}]          # ends today: already stopped
        visits = [{"when": TODAY}, {"when": TODAY + timedelta(days=7)}, {"when": TODAY + timedelta(days=8)}]
        d = reminders.digest(visits, [{"test_name": "Secret test"}], meds, TODAY)
        self.assertEqual(d, {"visits": 2, "suggested": 1, "meds_ending": 1})


class WhenToSend(unittest.TestCase):
    due = {"visits": 1, "suggested": 0, "meds_ending": 0}

    def test_only_when_something_is_due(self):
        self.assertFalse(reminders.worth_sending({"visits": 0, "suggested": 0, "meds_ending": 0}, None, NOW))
        self.assertTrue(reminders.worth_sending(self.due, None, NOW))
        self.assertTrue(reminders.worth_sending({"visits": 0, "suggested": 2, "meds_ending": 0}, None, NOW))

    def test_at_most_once_a_week(self):
        self.assertFalse(reminders.worth_sending(self.due, NOW - timedelta(days=6, hours=23), NOW))
        self.assertTrue(reminders.worth_sending(self.due, NOW - timedelta(days=7), NOW))


class Wording(unittest.TestCase):
    def test_numbers_only_never_names(self):
        d = {"visits": 2, "suggested": 1, "meds_ending": 1}
        subject, body = reminders.compose("Ravi", d, "https://app.example", "https://app.example/reminders/stop/x")
        self.assertEqual(subject, "Health Portfolio: 4 things need your attention")
        self.assertIn("2 doctor visits are in the next week", body)
        self.assertIn("1 check-up is suggested by your results", body)
        self.assertIn("1 medicine course ends within a week", body)
        self.assertIn("https://app.example/checkups", body)
        self.assertIn("https://app.example/reminders/stop/x", body)
        self.assertNotIn("Secret", body + subject)

    def test_singular(self):
        subject, _ = reminders.compose("A", {"visits": 1, "suggested": 0, "meds_ending": 0}, "u", "s")
        self.assertEqual(subject, "Health Portfolio: 1 thing needs your attention")

    def test_verification(self):
        subject, body = reminders.verification_email("Asha", "https://app.example/email/verify/abc")
        self.assertIn("https://app.example/email/verify/abc", body)
        self.assertIn("3 days", body)


class Emails(unittest.TestCase):
    def test_valid(self):
        for e in ("name@example.com", "first.last+tag@mail.co.in", " a@b.io "):
            self.assertTrue(valid_email(e), e)

    def test_invalid(self):
        for e in ("", "plain", "a@b", "a@b@c.com", "a b@c.com", "<a@b.com>", "a@b.com, c@d.com", "x" * 250 + "@b.com"):
            self.assertIsNone(valid_email(e), e)


if __name__ == "__main__":
    unittest.main()
