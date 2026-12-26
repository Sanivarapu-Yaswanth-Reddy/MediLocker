"""Tests for twofactor.py (two-step sign-in). No database needed.

Run from the project folder:   python -m unittest discover tests -v
"""
import base64
import hashlib
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import twofactor as T  # noqa: E402

RFC_SECRET = base64.b32encode(b"12345678901234567890").decode()   # the RFC 6238 test secret (SHA-1)


class Totp(unittest.TestCase):
    def test_rfc_6238_vectors(self):
        key = b"12345678901234567890"
        for t, code in ((59, "94287082"), (1111111109, "07081804"), (1111111111, "14050471"),
                        (1234567890, "89005924"), (2000000000, "69279037"), (20000000000, "65353130")):
            self.assertEqual(T.hotp(key, t // 30, digits=8, digest=hashlib.sha1), code)

    def test_six_digit_code_and_window(self):
        t = 1_800_000_000
        code = T.totp(RFC_SECRET, t)
        self.assertEqual(len(code), 6)
        self.assertEqual(T.verify(RFC_SECRET, code, None, t), T.step_at(t))
        self.assertEqual(T.verify(RFC_SECRET, code, None, t + 30), T.step_at(t))      # 30 s late: still fine
        self.assertIsNone(T.verify(RFC_SECRET, code, None, t + 90))                    # too late
        self.assertEqual(T.verify(RFC_SECRET, "  " + code[:3] + " " + code[3:], None, t), T.step_at(t))

    def test_a_code_works_only_once(self):
        t = 1_800_000_000
        code = T.totp(RFC_SECRET, t)
        used = T.verify(RFC_SECRET, code, None, t)
        self.assertIsNone(T.verify(RFC_SECRET, code, used, t))
        self.assertIsNone(T.verify(RFC_SECRET, T.totp(RFC_SECRET, t - 30), used, t))   # older step refused too
        self.assertEqual(T.verify(RFC_SECRET, T.totp(RFC_SECRET, t + 30), used, t + 30), used + 1)

    def test_wrong_codes_and_bad_input(self):
        t = 1_800_000_000
        good = T.totp(RFC_SECRET, t)
        wrong = str((int(good) + 1) % 10 ** 6).zfill(6)
        self.assertIsNone(T.verify(RFC_SECRET, wrong, None, t))
        for bad in ("", "12345", "1234567", "abcdef", None):
            self.assertIsNone(T.verify(RFC_SECRET, bad, None, t))
        self.assertIsNone(T.verify(None, good, None, t))
        self.assertIsNone(T.verify("not base32 !!", good, None, t))

    def test_new_secret_and_link(self):
        s = T.new_secret()
        self.assertEqual(len(s), 32)
        self.assertNotEqual(s, T.new_secret())
        uri = T.otpauth_uri(s, "demo_ravi")
        self.assertTrue(uri.startswith("otpauth://totp/Health%20Portfolio%3Ademo_ravi?"))
        self.assertIn("secret=" + s, uri)
        self.assertEqual(T.format_secret("ABCDEFGH"), "ABCD EFGH")


class BackupCodes(unittest.TestCase):
    def test_each_code_works_once(self):
        codes = T.new_backup_codes()
        self.assertEqual(len(set(codes)), 10)
        stored = T.hash_backup_codes(codes, "k")
        self.assertNotIn(codes[0].replace("-", ""), stored)
        ok, stored2 = T.use_backup(codes[3].lower().replace("-", " "), stored, "k")
        self.assertTrue(ok)
        self.assertEqual(T.backup_left(stored2), 9)
        ok, stored3 = T.use_backup(codes[3], stored2, "k")
        self.assertFalse(ok)
        self.assertEqual(stored3, stored2)

    def test_wrong_key_or_code_fails(self):
        codes = T.new_backup_codes(2)
        stored = T.hash_backup_codes(codes, "k")
        self.assertFalse(T.use_backup(codes[0], stored, "other")[0])
        self.assertFalse(T.use_backup("AAAAA-AAAAA", stored, "k")[0])
        self.assertFalse(T.use_backup("", None, "k")[0])
        self.assertEqual(T.backup_left(None), 0)


if __name__ == "__main__":
    unittest.main()
