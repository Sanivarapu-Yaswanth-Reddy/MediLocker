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
import logic  # noqa: E402
import standards as S  # noqa: E402

PATIENT = {"user_id": 1, "name": "Ravi (demo)", "gender": "MALE", "date_of_birth": date(1968, 3, 2),
           "locker_id": "482109375521", "abha_number": "91123456789012", "abha_address": "ravi@abdm"}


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
        self.assertEqual(S.clean_any_icd10("z99.9"), ("Z99.9", None))
        self.assertIsNotNone(S.clean_any_icd10("U07.1")[1], "WHO emergency U codes are not offered")
        self.assertEqual(S.suggest_icd10("  type 2 DIABETES mellitus "), "E11")
        self.assertIsNone(S.suggest_icd10("sugar"))

    def test_listed_names_still_match_the_apps_condition_groups(self):
        flags = lambda code: logic.condition_flags([S.ICD10_NAMES[code]])
        self.assertIn("diabetes", flags("E11"))
        self.assertNotIn("diabetes", flags("R73.0"), "prediabetes is not diabetes")
        self.assertIn("hypertension", flags("I10"))
        self.assertIn("kidney", flags("N18.9"))

    def test_abdm_identifiers(self):
        self.assertEqual(S.clean_abha_address(" Ravi.Kumar@ABDM "), ("ravi.kumar@abdm", None))
        self.assertEqual(S.clean_abha_address("test_1@sbx"), ("test_1@sbx", None))
        self.assertIsNotNone(S.clean_abha_address("ravi@gmail.com")[1])
        self.assertIsNotNone(S.clean_abha_address("ab@abdm")[1])
        self.assertEqual(S.clean_hfr("in2910000123"), ("IN2910000123", None))
        self.assertIsNotNone(S.clean_hfr("IN12")[1])
        self.assertEqual(S.clean_hpr("71-1234-5678-9012".replace("-", "")), ("71123456789012", None))
        self.assertEqual(S.clean_hpr("dr.rao@hpr.abdm"), ("dr.rao@hpr.abdm", None))
        self.assertIsNotNone(S.clean_hpr("rao")[1])

    def test_consent_artefact(self):
        req = {"request_id": 7, "status": "APPROVED", "purpose": "emergency", "created_at": datetime(2026, 12, 7, 10, 0),
               "decided_at": datetime(2026, 12, 7, 10, 2), "expires_at": datetime(2026, 12, 7, 14, 2)}
        art = S.consent_artefact(req, {"locker_id": "482109375521", "abha_address": None},
                                 {"name": "City Care", "hospital_code": "DEMOCITY", "hfr_id": "IN2910000123"},
                                 {"name": "Arjun Rao", "registration_no": "KMC-1", "hpr_id": None}, ["summary", "labs"])
        self.assertEqual(art["status"], "GRANTED")
        self.assertEqual(art["purpose"]["code"], "BTG")
        self.assertEqual(art["hiu"]["id"], "IN2910000123")
        self.assertEqual(art["patient"]["id"], "medilocker:482109375521")
        self.assertEqual(art["hiTypes"], ["WellnessRecord", "HealthDocumentRecord", "DiagnosticReport"])
        self.assertEqual(art["permission"]["dataEraseAt"], "2026-12-07T14:02:00")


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
        visits = [{"visit_date": date(2026, 9, 7), "diagnosis": "Hypertension review", "icd10_code": "I10", "treatment": "Amlodipine 5 mg",
                   "notes": "BP 138/88 <ok>", "follow_up": None, "created_at": datetime(2026, 9, 7, 10, 25),
                   "hospital_name": "City Care", "hfr_id": None, "staff_name": "Dr Rao", "hpr_id": None, "registration_no": "KMC-1"}]
        return F.build_bundle(PATIENT, results, conditions, allergies, meds, visits, now=datetime(2026, 12, 7, 9, 0), seed="t")

    def test_bundle_shape(self):
        b = self.bundle()
        kinds = [e["resource"]["resourceType"] for e in b["entry"]]
        self.assertEqual(kinds, ["Patient", "Observation", "Observation", "Condition", "AllergyIntolerance",
                                 "MedicationStatement", "Organization", "Practitioner", "Encounter", "Condition", "Composition"])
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

    def test_patient_condition_visit(self):
        e = [x["resource"] for x in self.bundle()["entry"]]
        self.assertEqual(e[0]["gender"], "male")
        self.assertIn({"type": {"text": "ABHA address"}, "system": F.ABHA_SYSTEM, "value": "ravi@abdm"}, e[0]["identifier"])
        self.assertEqual(e[3]["code"]["coding"][0]["code"], "E11")
        self.assertEqual(e[4]["reaction"][0]["severity"], "severe")
        self.assertEqual(e[5]["status"], "active")
        comp = e[10]
        self.assertEqual(comp["type"]["coding"][0]["code"], "371530004")
        self.assertIn("&lt;ok&gt;", str(comp), "narrative text is escaped")
        self.assertEqual(comp["date"][:19], "2026-09-07T10:25:00")
        self.assertRegex(comp["date"], r"[+-]\d\d:\d\d$", "a dateTime with a time has a time zone")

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
