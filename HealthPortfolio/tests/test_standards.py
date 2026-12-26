"""Tests for standards.py and fhir_export.py (version 4.2). No database or internet needed.
(dev/verify_codes.py checks the codes against the real LOINC and WHO ICD-10 lists.)

Run from the project folder:   python -m unittest discover tests -v
"""
import os
import re
import sys
import unittest
from datetime import date, datetime
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fhir_export as F  # noqa: E402
import standards as S  # noqa: E402

PATIENT = {"user_id": 1, "name": "Ravi (demo)", "gender": "MALE", "date_of_birth": date(1968, 3, 2)}


class Codes(unittest.TestCase):
    def test_every_test_has_a_valid_loinc_code(self):
        self.assertEqual(sorted(S.LOINC), list(range(1, 49)))
        for tid, (code, ucum, name) in S.LOINC.items():
            self.assertTrue(S.loinc_ok(code), f"test {tid}: {code}")
            self.assertTrue(ucum and name)
        self.assertEqual(len(set(c for c, _, _ in S.LOINC.values())), 48, "no code is used twice")

    def test_loinc_check_digit(self):
        self.assertEqual(S.loinc_check_digit("1558"), "6")
        self.assertTrue(S.loinc_ok("2093-3"))
        self.assertFalse(S.loinc_ok("2093-4"))
        self.assertFalse(S.loinc_ok("abc"))
        for code in S.LOINC_ALIASES:
            self.assertTrue(S.loinc_ok(code), code)

    def test_lookup_by_loinc(self):
        self.assertEqual(S.test_for_loinc("1558-6"), 5)
        self.assertEqual(S.test_for_loinc(" 2089-1 "), 34)       # an alias: LDL measured directly
        self.assertIsNone(S.test_for_loinc("0000-0"))

    def test_icd10_list_and_checks(self):
        self.assertTrue(all(S.icd10_ok(c) for c, _ in S.ICD10))
        self.assertEqual(len(S.ICD10_NAMES), len(S.ICD10), "no code is listed twice")
        self.assertEqual(S.clean_icd10(" e11 "), ("E11", None))
        self.assertEqual(S.clean_icd10(""), (None, None))
        self.assertIn("not an ICD-10", S.clean_icd10("diabetes")[1])
        self.assertIn("list", S.clean_icd10("Z99.9")[1])
        self.assertEqual(S.suggest_icd10("  type 2 DIABETES mellitus "), "E11")
        self.assertIsNone(S.suggest_icd10("sugar"))



class Fhir(unittest.TestCase):
    def bundle(self):
        results = [{"test_id": 5, "test_name": "Fasting Blood Glucose", "unit": "mg/dL", "val": Decimal("110.00"),
                    "test_date": date(2026, 12, 1), "status": "HIGH", "low": Decimal("70"), "high": Decimal("99"), "remarks": "fasting"},
                   {"test_id": 33, "test_name": "HDL Cholesterol", "unit": "mg/dL", "val": Decimal("52"),
                    "test_date": date(2026, 12, 1), "status": "NORMAL", "low": Decimal("40"), "high": None, "remarks": None}]
        conditions = [{"name": "Type 2 diabetes mellitus", "icd10_code": "E11", "is_active": True, "diagnosed_on": date(2024, 1, 5), "notes": None}]
        allergies = [{"substance": "Penicillin", "reaction": "Rash", "severity": "SEVERE"}]
        meds = [{"name": "Metformin", "dose": "500 mg", "how_often": "twice a day", "reason": "Diabetes",
                 "start_date": date(2024, 1, 5), "end_date": None}]
        return F.build_bundle(PATIENT, results, conditions, allergies, meds, now=datetime(2026, 12, 7, 9, 0), seed="t")

    def test_bundle_shape(self):
        b = self.bundle()
        kinds = [e["resource"]["resourceType"] for e in b["entry"]]
        self.assertEqual(kinds, ["Patient", "Observation", "Observation", "Condition", "AllergyIntolerance",
                                 "MedicationStatement"])
        self.assertEqual(b["type"], "collection")
        urls = {e["fullUrl"] for e in b["entry"]}
        refs = re.findall(r"'reference': '([^']+)'", str(b))
        self.assertTrue(refs and all(r in urls for r in refs), "every reference points into the bundle")
        self.assertEqual(self.bundle()["entry"][0]["fullUrl"], b["entry"][0]["fullUrl"], "seeded ids repeat")

    def test_observation(self):
        obs = self.bundle()["entry"][1]["resource"]
        self.assertEqual(obs["code"]["coding"][0], {"system": F.LOINC_SYSTEM, "code": "1558-6",
                                                    "display": "Fasting glucose [Mass/volume] in Serum or Plasma"})
        self.assertEqual(obs["valueQuantity"], {"value": 110, "unit": "mg/dL", "system": F.UCUM_SYSTEM, "code": "mg/dL"})
        self.assertEqual(obs["interpretation"][0]["coding"][0]["code"], "H")
        self.assertEqual(obs["referenceRange"][0]["high"]["value"], 99)
        hdl = self.bundle()["entry"][2]["resource"]
        self.assertNotIn("high", hdl["referenceRange"][0], "a one-sided range has no high")
        self.assertNotIn("note", hdl, "empty values are left out")

    def test_patient_condition_medicine(self):
        e = [x["resource"] for x in self.bundle()["entry"]]
        self.assertEqual(e[0]["gender"], "male")
        self.assertEqual([i["value"] for i in e[0]["identifier"]], ["1"])
        self.assertEqual(e[3]["code"]["coding"][0]["code"], "E11")
        self.assertEqual(e[4]["reaction"][0]["severity"], "severe")
        self.assertEqual(e[5]["status"], "active")
        self.assertEqual(e[0]["identifier"][0]["value"], "1", "the record is identified by its own number")

    def test_read_back(self):
        values, skipped = F.read_observations(self.bundle())
        self.assertEqual(values[5][0], "110")
        self.assertEqual(values[33][1], "2026-12-01")
        other = {"resourceType": "Bundle", "entry": [
            {"resource": {"resourceType": "Observation", "status": "final", "code": {"coding": [{"system": F.LOINC_SYSTEM, "code": "2345-7"}], "text": "Glucose"},
                          "valueQuantity": {"value": 6.1, "code": "mmol/L"}}},
            {"resource": {"resourceType": "Observation", "status": "final", "code": {"coding": [{"system": F.LOINC_SYSTEM, "code": "1558-6"}], "text": "FBS"},
                          "valueQuantity": {"value": 6.1, "code": "mmol/L"}}},
            {"resource": {"resourceType": "Observation", "status": "entered-in-error", "code": {"coding": [{"system": F.LOINC_SYSTEM, "code": "718-7"}]},
                          "valueQuantity": {"value": 13, "code": "g/dL"}}}]}
        values, skipped = F.read_observations(other)
        self.assertEqual(values, {})
        self.assertEqual(len(skipped), 3, "unknown code, wrong unit and entered-in-error are all explained")
        self.assertIn("not a FHIR", F.read_observations([1, 2])[1][0])


if __name__ == "__main__":
    unittest.main()
