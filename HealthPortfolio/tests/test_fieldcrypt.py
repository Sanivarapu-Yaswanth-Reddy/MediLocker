"""Tests for fieldcrypt.py (encryption at rest). No database needed.

Run from the project folder:   python -m unittest discover tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fieldcrypt as F  # noqa: E402

K1, K2 = F.new_key(), F.new_key()


class Encryption(unittest.TestCase):
    def setUp(self):
        self.ring = F.Keyring({"k1": K1}, "k1", "secret")

    def test_round_trip_and_unicode(self):
        for text in ("Penicillin", "Rash all over the body", "मधुमेह (diabetes)", "", "x" * 2000):
            stored = self.ring.enc(text)
            self.assertTrue(stored.startswith("enc1:k1:"))
            if text:
                self.assertNotIn(text[:8], stored)
            self.assertEqual(self.ring.dec(stored), text)

    def test_same_text_encrypts_differently_each_time(self):
        self.assertNotEqual(self.ring.enc("Asthma"), self.ring.enc("Asthma"))

    def test_none_and_plain_text_pass_through(self):
        self.assertIsNone(self.ring.enc(None))
        self.assertIsNone(self.ring.dec(None))
        self.assertEqual(self.ring.dec("plain text from version 4.0"), "plain text from version 4.0")
        self.assertEqual(self.ring.dec(42), 42)

    def test_a_changed_ciphertext_is_refused(self):
        stored = self.ring.enc("High blood pressure")
        body = stored.split(":", 2)[2]
        flipped = body[:20] + ("A" if body[20] != "A" else "B") + body[21:]
        self.assertEqual(self.ring.dec("enc1:k1:" + flipped), F.UNREADABLE)
        self.assertEqual(self.ring.dec("enc1:k1:short"), F.UNREADABLE)

    def test_wrong_or_unknown_key_is_refused(self):
        other = F.Keyring({"k1": K2}, "k1")
        self.assertEqual(other.dec(self.ring.enc("Diabetes")), F.UNREADABLE)
        self.assertEqual(F.Keyring({"k9": K1}, "k9").dec(self.ring.enc("Diabetes")), F.UNREADABLE)

    def test_rotation_to_a_new_key(self):
        old = self.ring.enc("Amlodipine")
        both = F.Keyring({"k1": K1, "k2": K2}, "k2")
        self.assertTrue(both.needs_work(old))
        new = both.rotate(old)
        self.assertTrue(new.startswith("enc1:k2:"))
        self.assertFalse(both.needs_work(new))
        self.assertEqual(F.Keyring({"k2": K2}, "k2").dec(new), "Amlodipine")
        self.assertTrue(both.needs_work("plain"))
        self.assertFalse(both.needs_work(None))
        self.assertFalse(both.needs_work(""))
        with self.assertRaises(ValueError):
            both.rotate("enc1:k1:" + "A" * 60)

    def test_blind_index_ignores_case_and_spaces_but_needs_the_secret(self):
        self.assertEqual(self.ring.blind("Penicillin"), self.ring.blind("  penicillin "))
        self.assertNotEqual(self.ring.blind("Penicillin"), self.ring.blind("Peanuts"))
        self.assertNotEqual(self.ring.blind("Penicillin"), F.Keyring({"k1": K1}, "k1", "other").blind("Penicillin"))
        self.assertEqual(len(self.ring.blind("x")), 64)

    def test_bad_keys_are_refused(self):
        for keys, current in (({}, "k1"), (None, "k1"), ({"k1": "too-short"}, "k1"), ({"K1": K1}, "K1"),
                              ({"k1": K1}, "k2")):
            with self.assertRaises(F.DataKeyError):
                F.Keyring(keys, current)

    def test_env_key_list(self):
        self.assertEqual(F.parse_env_keys(f"k1:{K1}, k2:{K2}"), {"k1": K1, "k2": K2})
        self.assertEqual(F.parse_env_keys(""), {})

    def test_decrypt_row(self):
        F.configure({"k1": K1}, "k1")
        row = {"name": F.enc("Asthma"), "n": 3, "plain": "x"}
        self.assertEqual(F.decrypt_row(row), {"name": "Asthma", "n": 3, "plain": "x"})
        self.assertTrue(F.is_encrypted(F.enc("y")))
        self.assertFalse(F.is_encrypted("y"))


if __name__ == "__main__":
    unittest.main()
