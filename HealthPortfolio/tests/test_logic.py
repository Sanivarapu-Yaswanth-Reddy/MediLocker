"""Tests for logic.py. They need no database.

Run from the project folder:   python -m unittest discover tests -v
"""
import os
import sys
import unittest
from datetime import date
from decimal import Decimal as D

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from logic import (add_changes, alert_message, bmi, body_metrics, build_chart, calc_age,  # noqa: E402
                   check_dob, check_password, check_username, classify, fmt_num,
                   hard_limit_error, parse_decimal, parse_int, parse_lifestyle,
                   pick_range, range_text, severity, unit_warning,
                   band_for, checkup_plan, condition_flags, egfr_ckd_epi_2021, healthy_weight,
                   heart_risk, is_bp_medicine, lifestyle_metrics_for, lifestyle_pct, lifestyle_state,
                   risk_level)
from datetime import timedelta  # noqa: E402


def rng(low, high, gender="ALL", a=18, b=120):
    return {"minimum_value": low, "maximum_value": high, "applicable_gender": gender, "age_min": a, "age_max": b}


class Numbers(unittest.TestCase):
    def test_fmt_num(self):
        self.assertEqual(fmt_num(D("12.500")), "12.5")
        self.assertEqual(fmt_num(D("12.000")), "12")
        self.assertEqual(fmt_num(D("150000.000")), "150,000")
        self.assertEqual(fmt_num(D("9999")), "9999")
        self.assertEqual(fmt_num(None), "—")
        self.assertEqual(fmt_num(0), "0")
        self.assertEqual(fmt_num(D("-0.000")), "0")
        self.assertEqual(fmt_num(7.25, 1), "7.3")
        self.assertEqual(fmt_num(D("1E+3")), "1000")

    def test_parse_decimal(self):
        self.assertEqual(parse_decimal("5.55", "V", D(0), D(10)), (D("5.55"), None))
        self.assertEqual(parse_decimal(" 1,500 ", "V", D(0), D(9999), places=0), (D("1500"), None))
        self.assertEqual(parse_decimal("", "V", D(0), D(10)), (None, None))
        self.assertIsNotNone(parse_decimal("", "V", D(0), D(10), required=True)[1])
        for bad in ("abc", "NaN", "inf", "-inf", "1e999999999", "--1", "5..5"):
            self.assertIsNotNone(parse_decimal(bad, "V", D(0), D(10))[1], bad)
        self.assertIsNotNone(parse_decimal("-1", "V", D(0), D(10))[1])
        self.assertIsNotNone(parse_decimal("11", "V", D(0), D(10))[1])

    def test_decimal_comma_is_not_thousands(self):
        # "5,4" must not silently become 54 (ten times too big)
        self.assertIn("dot", parse_decimal("5,4", "V", D(0), D(100))[1])
        self.assertIn("dot", parse_decimal("12,50", "V", D(0), D(100))[1])
        self.assertEqual(parse_decimal("7,200", "V", D(0), D(99999))[0], D("7200"))
        self.assertEqual(parse_decimal("1,234,567.5", "V", D(0), D(9999999))[0], D("1234567.50"))
        self.assertEqual(parse_decimal("5.", "V", D(0), D(10))[0], D("5.00"))
        self.assertEqual(parse_decimal(".5", "V", D(0), D(10))[0], D("0.50"))
        for bad in ("+5", "1e3", "١٢", "5 . 4x", "0x10", "1_000"):
            self.assertIsNotNone(parse_decimal(bad, "V", D(0), D(99999))[1], bad)
        self.assertIsNotNone(parse_int("1,50", "S", 0, 100000)[1])

    def test_parse_int(self):
        self.assertEqual(parse_int("8000", "S", 0, 100000), (8000, None))
        self.assertEqual(parse_int("8,000", "S", 0, 100000), (8000, None))
        for bad in ("7.5", "-3", "1e3", "١٢", "abc"):
            self.assertIsNotNone(parse_int(bad, "S", 0, 100000)[1], bad)


class People(unittest.TestCase):
    def test_age(self):
        self.assertEqual(calc_age(date(2000, 5, 10), date(2026, 5, 9)), 25)
        self.assertEqual(calc_age(date(2000, 5, 10), date(2026, 5, 10)), 26)
        self.assertEqual(calc_age(date(2004, 2, 29), date(2022, 2, 28)), 17)
        self.assertEqual(calc_age(date(2004, 2, 29), date(2022, 3, 1)), 18)

    def test_dob(self):
        today = date(2026, 6, 1)
        self.assertIsNone(check_dob(date(2008, 6, 1), today))
        self.assertIsNotNone(check_dob(date(2008, 6, 2), today))     # one day short of 18
        self.assertIsNotNone(check_dob(date(2027, 1, 1), today))     # future
        self.assertIsNotNone(check_dob(date(1900, 1, 1), today))     # over 120

    def test_username_password(self):
        self.assertIsNone(check_username("demo_1.a-b"))
        for bad in ("ab", "a" * 31, "has space", "émile", "x<script>"):
            self.assertIsNotNone(check_username(bad), bad)
        self.assertIsNone(check_password("abcd1234"))
        self.assertIsNotNone(check_password("abc123"))                # short
        self.assertIsNotNone(check_password("abcdefgh"))              # no number
        self.assertIsNotNone(check_password("12345678"))              # no letter
        self.assertIsNotNone(check_password("demo1234", "Demo1234"))  # same as username
        self.assertIsNotNone(check_password("a1" * 65))               # too long

    def test_bmi(self):
        self.assertEqual(bmi(D("170"), D("65")), (22.5, "Healthy range", "NORMAL"))
        self.assertIsNone(bmi(None, D("65")))
        self.assertEqual(bmi(170, 50)[1], "Underweight")
        h, w, err = body_metrics("100", "350")       # each fine alone, BMI 350
        self.assertIsNotNone(err)
        self.assertEqual(body_metrics("", ""), (None, None, None))


class Ranges(unittest.TestCase):
    rows = [rng(13.8, 17.2, "MALE"), rng(12.1, 15.1, "FEMALE")]

    def test_gender_specific(self):
        self.assertEqual(pick_range(self.rows, "MALE", 30), (D("13.8"), D("17.2"), False))
        self.assertEqual(pick_range(self.rows, "FEMALE", 30), (D("12.1"), D("15.1"), False))

    def test_other_gets_combined(self):
        self.assertEqual(pick_range(self.rows, "OTHER", 30), (D("12.1"), D("17.2"), True))

    def test_one_sided_combined(self):
        hdl = [rng(40, None, "MALE", 20), rng(50, None, "FEMALE", 20)]
        self.assertEqual(pick_range(hdl, "OTHER", 30), (D("40"), None, True))
        self.assertIsNone(pick_range(hdl, "OTHER", 19))             # under 20: no lipid range

    def test_own_gender_beats_all(self):
        rows = [rng(1, 2, "ALL"), rng(5, 6, "FEMALE")]
        self.assertEqual(pick_range(rows, "FEMALE", 40)[:2], (D(5), D(6)))
        self.assertEqual(pick_range(rows, "MALE", 40)[:2], (D(1), D(2)))

    def test_age_bands(self):
        ferritin = [rng(6, 175, "FEMALE", 18, 50), rng(11, 328, "FEMALE", 51, 120)]
        self.assertEqual(pick_range(ferritin, "FEMALE", 50)[:2], (D(6), D(175)))
        self.assertEqual(pick_range(ferritin, "FEMALE", 51)[:2], (D(11), D(328)))

    def test_classify(self):
        r = (D("70"), D("99"), False)
        self.assertEqual(classify(D("69.9"), r)[0], "LOW")
        self.assertEqual(classify(D("70"), r)[0], "NORMAL")      # limits are inclusive
        self.assertEqual(classify(D("99"), r)[0], "NORMAL")
        self.assertEqual(classify(99.1, r)[0], "HIGH")          # floats work too
        self.assertEqual(classify(D("5"), None)[0], "NO RANGE")
        self.assertEqual(classify(D("1"), (D(4), None, False))[0], "LOW")
        self.assertEqual(classify(D("9999"), (D(4), None, False))[0], "NORMAL")

    def test_range_text(self):
        self.assertEqual(range_text(D(70), D(99)), "70 – 99")
        self.assertEqual(range_text(D(4), None), "≥ 4")
        self.assertEqual(range_text(D(0), D("199.9")), "≤ 199.9")
        self.assertEqual(range_text(D(150000), D(400000)), "150,000 – 400,000")

    def test_severity_and_message(self):
        self.assertEqual(severity("LOW", D(15), D(20), D(50)), "HIGH")      # 25% below
        self.assertEqual(severity("LOW", D(16), D(20), D(50)), "MEDIUM")
        self.assertEqual(severity("HIGH", D(130), D(0), D("99.9")), "HIGH")
        self.assertEqual(severity("HIGH", 0.6, None, 0.5), "MEDIUM")       # float + Decimal mix
        msg = alert_message("Vitamin D", "ng/mL", "LOW", D("12.000"), D(20), D(50))
        self.assertEqual(msg, "Vitamin D is LOW: 12 ng/mL, below the reference range (20 – 50 ng/mL).")
        self.assertLessEqual(len(msg), 255)


class Sanity(unittest.TestCase):
    def test_hard_limits(self):
        self.assertIsNotNone(hard_limit_error(1, D("98.6")))   # °F typed into °C
        self.assertIsNone(hard_limit_error(1, D("37")))
        self.assertIsNotNone(hard_limit_error(6, D("48")))     # mmol/mol HbA1c
        self.assertIsNone(hard_limit_error(22, D("5000")))     # no hard limit for vitamin D

    def test_unit_warning(self):
        self.assertIsNotNone(unit_warning(10, D(250), D(150000), D(400000)))   # platelets ×10³
        self.assertIsNotNone(unit_warning(5, D("5.5"), D(70), D(99)))          # glucose mmol/L
        self.assertIsNotNone(unit_warning(32, D("5.2"), D(0), D("199.9")))     # cholesterol mmol/L
        self.assertIsNone(unit_warning(5, D(130), D(70), D(99)))               # high but plausible
        self.assertIsNone(unit_warning(19, D(30), D(4), None))                 # one-sided


class Lifestyle(unittest.TestCase):
    def test_parse(self):
        v, err = parse_lifestyle({"sleep_hours": "7.5", "steps": "8,000"})
        self.assertIsNone(err)
        self.assertEqual(v["sleep_hours"], D("7.50"))
        self.assertEqual(v["steps"], 8000)
        self.assertIsNone(v["water_liters"])
        self.assertIsNotNone(parse_lifestyle({"sleep_hours": "30"})[1])
        self.assertIsNotNone(parse_lifestyle({"sleep_hours": "20", "exercise_minutes": "300"})[1])
        self.assertIsNotNone(parse_lifestyle({"exercise_minutes": "20.5"})[1])


class Charts(unittest.TestCase):
    def test_changes(self):
        rows = add_changes([{"val": D(10)}, {"val": D(15)}, {"val": D(15)}, {"val": D(0)}, {"val": D(3)}])
        self.assertEqual([r["trend"] for r in rows], ["First", "Up", "Same", "Down", "Up"])
        self.assertEqual(rows[1]["pct"], 50.0)
        self.assertIsNone(rows[4]["pct"])          # previous value 0: no percentage

    def test_chart_edge_cases(self):
        self.assertIsNone(build_chart([]))
        one = build_chart([(date(2026, 1, 1), D(5), "LOW")], D(10), D(20))
        self.assertEqual(len(one["dots"]), 1)
        same = build_chart([(date(2026, 1, 1), D(5), "x"), (date(2026, 2, 1), D(5), "x")])
        self.assertNotEqual(same["dots"][0]["y"], None)
        same_day = build_chart([(date(2026, 1, 1), D(5), "x"), (date(2026, 1, 1), D(7), "x")])
        self.assertNotEqual(same_day["dots"][0]["x"], same_day["dots"][1]["x"])
        big = build_chart([(date(2025, 1, 1), D(150000), "x"), (date(2026, 1, 1), D(390000), "x")], D(150000), D(400000))
        self.assertTrue(big["band"])
        for c in (one, same, same_day, big):
            for d in c["dots"]:
                self.assertTrue(c["top"] - 1 <= d["y"] <= c["bottom"] + 1)
                self.assertTrue(c["left"] - 1 <= d["x"] <= c["right"] + 1)


if __name__ == "__main__":
    unittest.main()


class Bands(unittest.TestCase):
    def test_glucose_and_hba1c(self):
        self.assertEqual(band_for(5, D(112), "HIGH")[1], "BORDER")
        self.assertEqual(band_for(5, D(126), "HIGH")[1], "HIGH")
        self.assertEqual(band_for(6, D("5.7"), "HIGH")[1], "BORDER")
        self.assertEqual(band_for(6, D("6.5"), "HIGH")[1], "HIGH")

    def test_only_for_high_and_known_tests(self):
        self.assertIsNone(band_for(5, D(60), "LOW"))
        self.assertIsNone(band_for(22, D(200), "HIGH"))
        # just above the range but below the first band still counts as the first band
        self.assertEqual(band_for(3, D("120.5"), "HIGH")[1], "BORDER")

    def test_borderline_is_medium_and_named(self):
        self.assertEqual(severity("HIGH", D(125), D(70), D(99), "BORDER"), "MEDIUM")   # 26% over, but borderline
        self.assertEqual(severity("HIGH", D(125), D(70), D(99)), "HIGH")
        self.assertIn("prediabetes", alert_message("Glucose", "mg/dL", "HIGH", D(110), D(70), D(99),
                                                   "In the prediabetes range (100–125)"))


class Calculations(unittest.TestCase):
    def test_egfr(self):
        self.assertEqual(egfr_ckd_epi_2021(D("0.8"), 60, "FEMALE"), 84)
        self.assertEqual(egfr_ckd_epi_2021(D("1.0"), 50, "MALE"), 92)
        self.assertIsNone(egfr_ckd_epi_2021(D("1.0"), 50, "OTHER"))
        self.assertGreater(egfr_ckd_epi_2021(D("0.7"), 40, "MALE"), egfr_ckd_epi_2021(D("1.4"), 40, "MALE"))

    def test_heart_risk_matches_published_example(self):
        # D'Agostino 2008 worked example: woman 61, TC 180, HDL 47, SBP 124 untreated, smoker -> 10.48%
        self.assertEqual(heart_risk(61, "FEMALE", 180, 47, 124, False, True, False), 10.5)

    def test_heart_risk_rules(self):
        base = heart_risk(55, "MALE", 200, 45, 130, False, False, False)
        self.assertGreater(heart_risk(55, "MALE", 200, 45, 130, False, True, False), base)   # smoking
        self.assertGreater(heart_risk(55, "MALE", 200, 45, 130, True, False, False), base)   # treated BP
        self.assertGreater(heart_risk(55, "MALE", 200, 45, 130, False, False, True), base)   # diabetes
        self.assertIsNone(heart_risk(25, "MALE", 200, 45, 130, False, False, False))         # too young
        self.assertIsNone(heart_risk(55, "OTHER", 200, 45, 130, False, False, False))
        self.assertEqual([risk_level(x) for x in (9.9, 10, 19.9, 20)], ["low", "intermediate", "intermediate", "high"])


class Record(unittest.TestCase):
    def test_condition_flags(self):
        self.assertEqual(condition_flags(["Type 2 Diabetes", "High BP", "Hypothyroidism"]),
                         {"diabetes", "hypertension", "thyroid"})
        self.assertEqual(condition_flags(["Heart bypass surgery"]), {"heart"})     # "bypass" is not "bp"
        self.assertEqual(condition_flags(["Sugar"]), {"diabetes"})
        self.assertEqual(condition_flags(["Prediabetes", "Pre-diabetes"]), set())   # not diabetes
        self.assertEqual(condition_flags([""]), set())

    def test_bp_medicine(self):
        self.assertTrue(is_bp_medicine("Amlodipine", None))
        self.assertTrue(is_bp_medicine("Tab X", "for high blood pressure"))
        self.assertFalse(is_bp_medicine("Metformin", "Diabetes"))


class PersonalTargets(unittest.TestCase):
    def test_weight_waist_alcohol(self):
        self.assertEqual(healthy_weight(D(170)), (D("53.5"), D("72.0")))
        self.assertIsNone(healthy_weight(None))
        m = lifestyle_metrics_for(D(170), "FEMALE")
        self.assertEqual(lifestyle_state(m["weight_kg"], D(80)), "over")
        self.assertEqual(lifestyle_state(m["weight_kg"], D(60)), "ok")
        self.assertEqual(lifestyle_state(m["waist_cm"], D(85)), "over")             # women: under 80
        self.assertEqual(lifestyle_state(lifestyle_metrics_for(None, "MALE")["waist_cm"], D(85)), "ok")
        self.assertIsNone(lifestyle_state(lifestyle_metrics_for(None, "MALE")["weight_kg"], D(80)))   # no height
        self.assertEqual(m["alcohol_drinks"]["target_max"], D(1))

    def test_bars(self):
        m = lifestyle_metrics_for(None, "MALE")
        self.assertEqual(lifestyle_pct(m["cigarettes"], D(0)), 0)
        self.assertEqual(lifestyle_pct(m["cigarettes"], D(3)), 100)
        self.assertEqual(lifestyle_pct(m["steps"], D(3500)), 50)
        self.assertEqual(lifestyle_pct(m["steps"], D(20000)), 100)

    def test_parse_new_fields(self):
        v, err = parse_lifestyle({"weight_kg": "70.25", "cigarettes": "3", "alcohol_drinks": "1.5"})
        self.assertIsNone(err)
        self.assertEqual((v["weight_kg"], v["cigarettes"], v["alcohol_drinks"]), (D("70.3"), 3, D("1.5")))
        self.assertIsNotNone(parse_lifestyle({"weight_kg": "10"})[1])
        self.assertIsNotNone(parse_lifestyle({"cigarettes": "2.5"})[1])


class Checkups(unittest.TestCase):
    today = date(2026, 12, 6)

    def plan(self, age=30, gender="MALE", tests=None, done=None, flags=(), smoking=None, bmi_value=22):
        return {i["key"]: i for i in checkup_plan(age, gender, self.today, tests or {}, done or {}, set(flags),
                                                  smoking, bmi_value, {22: "Vitamin D"})}

    def test_young_adult(self):
        p = self.plan()
        self.assertEqual(p["bp"]["every"], "every 3 years")
        self.assertNotIn("glucose", p)                      # under 35 with a normal BMI
        self.assertNotIn("breast", p)
        self.assertEqual(p["bp"]["state"], "missing")

    def test_women_screening_by_age(self):
        self.assertIn("cervical", self.plan(30, "FEMALE"))
        self.assertNotIn("breast", self.plan(30, "FEMALE"))
        self.assertIn("breast", self.plan(45, "FEMALE"))
        self.assertIn("bone", self.plan(66, "FEMALE"))
        self.assertNotIn("cervical", self.plan(70, "FEMALE"))

    def test_conditions_and_results_shorten_intervals(self):
        p = self.plan(50, flags={"diabetes"})
        self.assertEqual(p["glucose"]["every"], "every 3 months")
        self.assertIn("kidney", p)
        self.assertIn("flu", p)
        self.assertEqual(p["eyes"]["every"], "every year")
        p = self.plan(30, tests={3: (self.today - timedelta(days=40), "HIGH")})
        self.assertEqual(p["bp"]["state"], "overdue")       # a high reading: repeat within a month
        p = self.plan(36, bmi_value=26)
        self.assertEqual(p["glucose"]["every"], "every 3 years")
        d = self.today - timedelta(days=10)
        self.assertEqual(self.plan(40, tests={5: (d, "BORDER")})["glucose"]["every"], "every year")    # prediabetes
        self.assertEqual(self.plan(40, tests={5: (d, "HIGH")})["glucose"]["every"], "every month")     # confirm diabetes
        self.assertEqual(self.plan(40, tests={3: (d, "BORDER")})["bp"]["every"], "every 6 months")
        self.assertEqual(self.plan(40, tests={39: (d, "HIGH")})["kidney"]["every"], "every 3 months")  # no conditions needed

    def test_due_states_and_doctor_date(self):
        p = self.plan(tests={32: (self.today - timedelta(days=100), "NORMAL")})
        self.assertEqual(p["lipids"]["state"], "ok")
        p = self.plan(done={"dental": (self.today - timedelta(days=330), None)})
        self.assertEqual(p["dental"]["state"], "soon")
        nd = self.today + timedelta(days=3000)
        p = self.plan(done={"dental": (self.today - timedelta(days=400), nd)})
        self.assertEqual((p["dental"]["due"], p["dental"]["state"]), (nd, "ok"))

    def test_retest_and_lung(self):
        p = self.plan(tests={22: (self.today - timedelta(days=100), "LOW")})
        self.assertEqual(p["retest-22"]["name"], "Repeat Vitamin D")
        self.assertEqual(p["retest-22"]["state"], "overdue")
        self.assertNotIn("lung", self.plan(55, smoking="NEVER"))
        self.assertIn("lung", self.plan(55, smoking="FORMER"))

    def test_sorted_overdue_first(self):
        states = [i["state"] for i in checkup_plan(50, "MALE", self.today,
                                                   {3: (self.today - timedelta(days=500), "NORMAL")},
                                                   {"dental": (self.today, None)}, set())]
        order = {"overdue": 0, "missing": 1, "soon": 2, "ok": 3}
        self.assertEqual(states, sorted(states, key=order.get))

