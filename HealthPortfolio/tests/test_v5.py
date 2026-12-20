"""Tests for the pure parts of version 5.0: phone health imports, blood pressure and unit entry,
trend lines, document types, anonymised statistics and languages. No database needed.

Run from the project folder:   python -m unittest discover tests -v
"""
import io
import os
import sys
import unittest
import zipfile
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import health_import as H  # noqa: E402
import i18n  # noqa: E402
import logic  # noqa: E402
import public_stats as PS  # noqa: E402
import report_reader as RR  # noqa: E402

TODAY = date(2026, 12, 7)
APPLE = b"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE HealthData [
<!ELEMENT HealthData (ExportDate,Me,(Record)*)>
<!ATTLIST Record type CDATA #REQUIRED>
]>
<HealthData locale="en_IN"><ExportDate value="2026-12-07 08:00:00 +0530"/><Me/>
<Record type="HKQuantityTypeIdentifierStepCount" unit="count" value="4000" startDate="2026-12-05 08:00:00 +0530" endDate="2026-12-05 08:30:00 +0530"/>
<Record type="HKQuantityTypeIdentifierStepCount" unit="count" value="2100" startDate="2026-12-05 18:00:00 +0530" endDate="2026-12-05 18:40:00 +0530"/>
<Record type="HKQuantityTypeIdentifierBodyMass" unit="kg" value="80.2" startDate="2026-12-05 07:00:00 +0530" endDate="2026-12-05 07:00:00 +0530"/>
<Record type="HKQuantityTypeIdentifierBodyMass" unit="lb" value="176.4" startDate="2026-12-06 07:00:00 +0530" endDate="2026-12-06 07:00:00 +0530"/>
<Record type="HKCategoryTypeIdentifierSleepAnalysis" value="HKCategoryValueSleepAnalysisInBed" startDate="2026-12-05 22:30:00 +0530" endDate="2026-12-06 06:30:00 +0530"/>
<Record type="HKCategoryTypeIdentifierSleepAnalysis" value="HKCategoryValueSleepAnalysisAsleepCore" startDate="2026-12-05 23:00:00 +0530" endDate="2026-12-06 03:00:00 +0530"/>
<Record type="HKCategoryTypeIdentifierSleepAnalysis" value="HKCategoryValueSleepAnalysisAsleepREM" startDate="2026-12-06 03:00:00 +0530" endDate="2026-12-06 06:00:00 +0530"/>
<Record type="HKQuantityTypeIdentifierBloodPressureSystolic" unit="mmHg" value="128" startDate="2026-12-06 09:00:00 +0530" endDate="2026-12-06 09:00:00 +0530"/>
<Record type="HKQuantityTypeIdentifierHeartRate" unit="count/min" value="88" startDate="2026-12-06 09:00:00 +0530" endDate="2026-12-06 09:00:00 +0530"/>
<Record type="HKQuantityTypeIdentifierStepCount" unit="count" value="999" startDate="2024-01-01 08:00:00 +0530" endDate="2024-01-01 08:30:00 +0530"/>
</HealthData>"""


class PhoneImport(unittest.TestCase):
    def test_apple_health(self):
        days = H.parse_apple(APPLE, TODAY)
        self.assertEqual(days[date(2026, 12, 5)]["steps"], 6100, "steps are added up")
        self.assertEqual(days[date(2026, 12, 5)]["weight_kg"], Decimal("80.2"))
        self.assertEqual(days[date(2026, 12, 6)]["weight_kg"], Decimal("80.0"), "pounds become kg")
        self.assertEqual(days[date(2026, 12, 6)]["sleep_hours"], Decimal("7.0"), "only time asleep counts, not time in bed")
        self.assertEqual(days[date(2026, 12, 6)]["systolic"], 128)
        self.assertNotIn("resting_heart_rate", days[date(2026, 12, 6)], "heart rate during the day is not resting heart rate")
        self.assertNotIn(date(2024, 1, 1), days, "older than a year is left out")

    def test_zip_and_bad_files(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("apple_health_export/export.xml", APPLE)
            z.writestr("apple_health_export/export_cda.xml", b"<x/>")
        self.assertEqual(H.open_apple_export(buf.getvalue()), APPLE)
        with self.assertRaises(H.ImportError_):
            H.parse_apple(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><HealthData>&a;</HealthData>', TODAY)
        with self.assertRaises(H.ImportError_):
            H.parse_apple(b"<other/>", TODAY)
        with self.assertRaises(H.ImportError_):
            H.parse_apple(b"<HealthData><Record type='HKQuantityTypeIdentifierStepCount'", TODAY)
        with self.assertRaises(H.ImportError_):
            H.open_apple_export(b"PK\x03\x04broken")

    def test_csv(self):
        days = H.parse_csv("Date,Steps,Weight,SBP,DBP\n2026-12-01,7000,81.5,132,84\n2026-12-02,99999999,10,,\nbad,1,1,1,1\n", TODAY)
        self.assertEqual(days[date(2026, 12, 1)], {"steps": 7000, "weight_kg": Decimal("81.5"), "systolic": 132, "diastolic": 84})
        self.assertNotIn(date(2026, 12, 2), days, "impossible values are dropped")
        with self.assertRaises(H.ImportError_):
            H.parse_csv("steps\n100\n", TODAY)
        self.assertEqual(H.summary(days)["counts"]["steps"], 1)


class Entry(unittest.TestCase):
    def test_blood_pressure_pair(self):
        self.assertEqual(RR.split_bp(" 120 / 80 "), ("120", "80"))
        self.assertIsNone(RR.split_bp("120"))
        self.assertIsNone(RR.split_bp("120/80/70"))

    def test_unit_choices_follow_the_pdf_reader(self):
        self.assertEqual(RR.alt_units(5), ["mmol/L"])
        self.assertEqual(RR.alt_units(1), [])
        value, note = RR.convert(32, Decimal("5.2"), "mmol/l")
        self.assertEqual(value, Decimal("201"))
        self.assertIn("5.2 mmol/L", note)
        self.assertIn("mmol/L", RR.ALL_ALT_UNITS)

    def test_sparkline(self):
        self.assertIsNone(logic.sparkline([5]))
        pts = logic.sparkline([1, 3, 2], width=120, height=28).split()
        self.assertEqual(len(pts), 3)
        self.assertEqual(pts[0], "2.0,25.0")       # the lowest value at the bottom
        self.assertEqual(pts[1], "60.0,3.0")       # the highest at the top
        self.assertEqual(len(logic.sparkline([4, 4]).split()), 2, "a flat line still draws")


class Documents(unittest.TestCase):
    def test_types_come_from_the_content(self):
        import app  # noqa: F401    the app first: it loads documents.py (no database connection is made)
        import documents
        sniff = documents.sniff
        self.assertEqual(sniff(b"%PDF-1.7 ...")[0], "application/pdf")
        self.assertEqual(sniff(b"\x89PNG\r\n\x1a\n....")[0], "image/png")
        self.assertEqual(sniff(b"\xff\xd8\xff\xe0....")[0], "image/jpeg")
        self.assertEqual(sniff(b"<html><script>"), (None, None))
        self.assertEqual(sniff(b"MZ\x90\x00"), (None, None))


class Stats(unittest.TestCase):
    def setUp(self):
        self.people = ([{"user_id": i, "date_of_birth": date(1970, 1, 1), "gender": "MALE", "managed_by": None} for i in range(1, 8)]
                       + [{"user_id": 50, "date_of_birth": date(2020, 1, 1), "gender": "FEMALE", "managed_by": 1}])
        self.conditions = [{"user_id": i, "icd10_code": "E11", "is_active": True} for i in range(1, 7)] + \
                          [{"user_id": 7, "icd10_code": "F32.9", "is_active": True}, {"user_id": 50, "icd10_code": "J45.9", "is_active": True}]
        self.latest = {(i, 6): Decimal("7.0") if i <= 3 else Decimal("5.5") for i in range(1, 8)}

    def test_small_numbers_are_hidden(self):
        rep = PS.build(self.people, self.conditions, self.latest, [{"kind": "REQUEST", "status": "APPROVED"}], TODAY)
        text = PS.as_text(rep)
        self.assertIn("Diabetes, thyroid and metabolism | 6 | 86%", text)
        self.assertIn("Mental health | <5 | 14%", text, "one person is shown as <5")
        self.assertNotIn("Breathing", text, "a child's condition is left out of adult measures")
        self.assertIn("HbA1c 6.5% or more (diabetes range) | 7 | 43%", text)
        self.assertIn("Hospital requests | <5", text)
        self.assertEqual(rep["children"], "<5")

    def test_too_few_people_gives_no_percentage(self):
        rep = PS.build(self.people[:3], [], {(1, 6): Decimal("8")}, [], TODAY)
        self.assertIn("| <5 | too few", PS.as_text(rep))
        self.assertNotIn("<script", PS.as_html(rep))

    def test_chapters(self):
        self.assertEqual(PS.chapter("E11"), "Diabetes, thyroid and metabolism")
        self.assertEqual(PS.chapter("D50.9"), "Blood and anaemia")
        self.assertEqual(PS.chapter("C50.9"), "Cancers")
        self.assertIsNone(PS.chapter("Z99"))


class Languages(unittest.TestCase):
    def test_hindi_with_english_fallback(self):
        self.assertEqual(i18n.translate("Log in", "hi"), "लॉग इन")
        self.assertEqual(i18n.translate("Log in", "en"), "Log in")
        self.assertEqual(i18n.translate("Not translated yet", "hi"), "Not translated yet")
        self.assertTrue(all(v.strip() for v in i18n.HI.values()))


if __name__ == "__main__":
    unittest.main()
