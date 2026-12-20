"""Tests for report_reader.py (reading values out of lab report text). No database needed.

Run from the project folder:   python -m unittest discover tests -v
"""
import os
import sys
import unittest
from datetime import date
from decimal import Decimal as D

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from report_reader import find_report_date, pdf_text, read_line, read_report  # noqa: E402


def one(line):
    """(test_id, value, note) for a line with one result, or None."""
    found = read_line(line)
    return found[0] if found else None


class Names(unittest.TestCase):
    def test_common_lab_names(self):
        cases = {
            "HAEMOGLOBIN 13.1 g/dL 13.0 - 17.0": 7, "Hb 12.0 g/dL": 7,
            "Fasting Blood Sugar (FBS) : 96 mg/dl 70 - 100": 5, "Glucose - Fasting 96 mg/dL": 5,
            "HbA1c 6.1 %": 6, "Glycosylated Hemoglobin 6.1 %": 6,
            "SGPT 40 U/L": 41, "ALT (SGPT) 40 U/L": 41, "SGOT 30 U/L": 42,
            "Total Leucocyte Count 7200 /cumm": 9, "TLC 7200": 9, "PCV 42 %": 11,
            "Serum Creatinine 0.9 mg/dL": 36, "eGFR 96 mL/min/1.73m2": 37, "Uric Acid 5.1 mg/dL": 40,
            "Urine Albumin/Creatinine Ratio 12 mg/g": 39, "TSH 2.1 uIU/mL": 46, "Free T4 1.2 ng/dL": 47,
            "Vitamin B12 350 pg/mL": 20, "25-OH Vitamin D 32 ng/mL": 22, "Folate 8 ng/mL": 19,
            "Sodium (Na+) 139 mmol/L": 28, "Potassium 4.2 mmol/L": 29, "Serum Ferritin 45 ng/mL": 27,
            "HDL Cholesterol 48 mg/dL": 33, "LDL Cholesterol, Direct 110 mg/dL": 34, "Triglycerides 140 mg/dL": 35,
            "Cholesterol, Total 190 mg/dL": 32, "Serum Cholesterol 190": 32, "Alkaline Phosphatase 80 U/L": 45,
            "Albumin 4.2 g/dL": 44, "C-Reactive Protein 2.1 mg/L": 48, "Bilirubin (Total) 0.8 mg/dL": 43,
        }
        for line, tid in cases.items():
            with self.subTest(line=line):
                self.assertEqual(one(line)[0], tid)

    def test_lines_that_are_not_the_plain_result(self):
        for line in ("MCH 29 pg", "MCHC 33 g/dL", "Estimated Average Glucose 128 mg/dL", "VLDL Cholesterol 32 mg/dL",
                     "Chol/HDL Ratio 4.1", "LDL/HDL Ratio 2.5", "Non-HDL Cholesterol 150", "Bilirubin Direct 0.2",
                     "Albumin/Globulin Ratio 1.4", "Urine Creatinine 120 mg/dL", "Total Iron Binding Capacity 350",
                     "Glucose Post Prandial 140 mg/dL", "Glucose Random 120", "HBsAg Non reactive", "Vitamin K NA",
                     "Method: HPLC 2.5", "Ionized Calcium 1.2 mmol/L", "Neutrophils 60 %", "Remarks: NA 12"):
            with self.subTest(line=line):
                self.assertIsNone(one(line))

    def test_numbers_in_names_are_not_values(self):
        self.assertEqual(one("Vitamin D, 25-Hydroxy 42 ng/mL")[1], D(42))
        self.assertEqual(one("TSH 3rd Generation 3.2 uIU/mL")[1], D("3.2"))
        self.assertEqual(one("Vitamin B 12 400 pg/mL")[1], D(400))
        self.assertEqual(one("Hb:13.1g/dL")[1], D("13.1"))
        self.assertEqual(one("TLC 7,200 /cumm")[1], D(7200))

    def test_blood_pressure_pair(self):
        self.assertEqual([(t, v) for t, v, _ in read_line("Blood Pressure 128/84 mmHg")], [(3, D(128)), (4, D(84))])


class Units(unittest.TestCase):
    def test_conversions(self):
        cases = {
            "Glucose Fasting 5.5 mmol/L": (5, D(99)),
            "HbA1c 48 mmol/mol": (6, D("6.5")),
            "Haemoglobin 135 g/L": (7, D("13.5")),
            "Platelet Count 2.5 lakhs/cumm": (10, D(250000)),
            "Platelet Count 250 10^3/uL": (10, D(250000)),
            "WBC 7.2 x10^9/L": (9, D(7200)),
            "Total Cholesterol 5.2 mmol/L": (32, D(201)),
            "Triglycerides 1.7 mmol/L": (35, D(151)),
            "Creatinine 88 umol/L": (36, D("1.00")),
            "Vitamin D 75 nmol/L": (22, D("30.0")),
            "Vitamin B12 300 pmol/L": (20, D(407)),
            "Uric Acid 360 µmol/L": (40, D("6.1")),
            "CRP 0.5 mg/dL": (48, D("5.0")),
            "Haematocrit 0.42 L/L": (11, D("42.0")),
        }
        for line, (tid, value) in cases.items():
            with self.subTest(line=line):
                t, v, note = one(line)
                self.assertEqual((t, v), (tid, value))
                self.assertTrue(note)

    def test_units_already_right_are_kept(self):
        self.assertEqual(one("Glucose Fasting 99 mg/dL")[1:], (D(99), None))
        self.assertEqual(one("Platelet Count 250000 /cumm")[1:], (D(250000), None))

    def test_urea_becomes_bun(self):
        tid, v, note = one("Blood Urea 32 mg/dL 17 - 43")
        self.assertEqual((tid, v), (38, D("15.0")))
        self.assertIn("urea", note)
        self.assertEqual(one("BUN 15 mg/dL")[:2], (38, D(15)))       # already BUN: no conversion

    def test_less_than(self):
        tid, v, note = one("hs-CRP < 0.5 mg/L")
        self.assertEqual((tid, v), (48, D("0.5")))
        self.assertIn("<0.5", note)


class Dates(unittest.TestCase):
    today = date(2026, 12, 6)

    def test_collection_date_beats_others(self):
        lines = ["DOB: 12/04/1985", "Reported on: 05-Dec-2026", "Sample collected: 02/12/2026 08:00"]
        self.assertEqual(find_report_date(lines, date(1985, 4, 12), self.today), date(2026, 12, 2))

    def test_formats(self):
        for text, d in (("Date: 2026-11-30", date(2026, 11, 30)), ("Date 30 Nov 2026", date(2026, 11, 30)),
                        ("Collected Nov 30, 2026", date(2026, 11, 30)), ("Collected 30.11.2026", date(2026, 11, 30))):
            with self.subTest(text=text):
                self.assertEqual(find_report_date([text], None, self.today), d)

    def test_future_and_birth_dates_ignored(self):
        self.assertIsNone(find_report_date(["Date of birth 01/01/1990", "Next visit 01/01/2027"], None, self.today))


class WholeReport(unittest.TestCase):
    def test_first_value_of_each_test_wins(self):
        r = read_report("Hemoglobin 12.5 g/dL\nSummary\nHemoglobin 99 g/dL\n", None, date(2026, 12, 6))
        self.assertEqual([(i["test_id"], i["value"]) for i in r["items"]], [(7, D("12.5"))])
        self.assertIsNone(r["date"])

    def test_not_a_pdf(self):
        text, err = pdf_text(b"hello, I am a text file")
        self.assertIsNone(text)
        self.assertIn("not a PDF", err)

    def test_broken_pdf_does_not_crash(self):
        text, err = pdf_text(b"%PDF-1.4\n this is not really a pdf")
        self.assertIsNone(text)
        self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
