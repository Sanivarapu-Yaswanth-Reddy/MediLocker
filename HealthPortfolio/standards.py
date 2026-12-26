"""Health data standards (version 4.2): the codes that let other systems understand this app's data.

- LOINC: an international code for each lab test and measurement, so "Fasting Blood Glucose" is
  1558-6 everywhere. This material contains content from LOINC (https://loinc.org). LOINC is
  copyright Regenstrief Institute, Inc. and the LOINC Committee and is available at no cost under
  the license at https://loinc.org/kb/license/.
- UCUM: the standard way to write units ("mg/dL", "10*6/uL", "mm[Hg]").
- ICD-10 (WHO): codes for diagnoses, used by Indian hospitals and ABDM. Only common 3-4 character
  codes are listed here.

Every LOINC code below was checked against the US National Library of Medicine's LOINC search and
by its check digit, and every ICD-10 code against WHO's ICD-10 tabular list (dev/verify_codes.py).
No Flask and no database here.
"""
import re

# test_id: (LOINC code, UCUM unit, LOINC long common name)
LOINC = {
    1: ("8310-5", "Cel", "Body temperature"),
    2: ("8867-4", "/min", "Heart rate"),
    3: ("8480-6", "mm[Hg]", "Systolic blood pressure"),
    4: ("8462-4", "mm[Hg]", "Diastolic blood pressure"),
    5: ("1558-6", "mg/dL", "Fasting glucose [Mass/volume] in Serum or Plasma"),
    6: ("4548-4", "%", "Hemoglobin A1c/Hemoglobin.total in Blood"),
    7: ("718-7", "g/dL", "Hemoglobin [Mass/volume] in Blood"),
    8: ("789-8", "10*6/uL", "Erythrocytes [#/volume] in Blood by Automated count"),
    9: ("6690-2", "/uL", "Leukocytes [#/volume] in Blood by Automated count"),
    10: ("777-3", "/uL", "Platelets [#/volume] in Blood by Automated count"),
    11: ("4544-3", "%", "Hematocrit [Volume Fraction] of Blood by Automated count"),
    12: ("2923-1", "ug/dL", "Retinol [Mass/volume] in Serum or Plasma"),
    13: ("20468-5", "nmol/L", "Thiamine [Moles/volume] in Serum or Plasma"),
    14: ("2924-9", "ng/mL", "Riboflavin [Mass/volume] in Serum or Plasma"),
    15: ("56961-6", "ng/mL", "Nicotinamide [Mass/volume] in Serum or Plasma"),
    16: ("2722-7", "ng/mL", "Pantothenate [Mass/volume] in Serum, Plasma or Blood"),
    17: ("30552-4", "ng/mL", "Pyridoxal phosphate [Mass/volume] in Serum or Plasma"),
    18: ("1980-2", "ng/mL", "Biotin [Mass/volume] in Serum or Plasma"),
    19: ("2284-8", "ng/mL", "Folate [Mass/volume] in Serum or Plasma"),
    20: ("2132-9", "pg/mL", "Cobalamin (Vitamin B12) [Mass/volume] in Serum or Plasma"),
    21: ("1903-4", "mg/dL", "Ascorbate [Mass/volume] in Serum or Plasma"),
    22: ("62292-8", "ng/mL", "25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Mass/volume] in Serum or Plasma"),
    23: ("1823-4", "mg/L", "Alpha tocopherol [Mass/volume] in Serum or Plasma"),
    24: ("9622-2", "ng/mL", "Phytonadione [Mass/volume] in Serum or Plasma"),
    25: ("17861-6", "mg/dL", "Calcium [Mass/volume] in Serum or Plasma"),
    26: ("19123-9", "mg/dL", "Magnesium [Mass/volume] in Serum or Plasma"),
    27: ("2276-4", "ng/mL", "Ferritin [Mass/volume] in Serum or Plasma"),
    28: ("2951-2", "mmol/L", "Sodium [Moles/volume] in Serum or Plasma"),
    29: ("2823-3", "mmol/L", "Potassium [Moles/volume] in Serum or Plasma"),
    30: ("2075-0", "mmol/L", "Chloride [Moles/volume] in Serum or Plasma"),
    31: ("2498-4", "ug/dL", "Iron [Mass/volume] in Serum or Plasma"),
    32: ("2093-3", "mg/dL", "Cholesterol [Mass/volume] in Serum or Plasma"),
    33: ("2085-9", "mg/dL", "Cholesterol in HDL [Mass/volume] in Serum or Plasma"),
    34: ("13457-7", "mg/dL", "Cholesterol in LDL [Mass/volume] in Serum or Plasma by calculation"),
    35: ("2571-8", "mg/dL", "Triglyceride [Mass/volume] in Serum or Plasma"),
    36: ("2160-0", "mg/dL", "Creatinine [Mass/volume] in Serum or Plasma"),
    37: ("98979-8", "mL/min/{1.73_m2}",
         "Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M"),
    38: ("3094-0", "mg/dL", "Urea nitrogen [Mass/volume] in Serum or Plasma"),
    39: ("9318-7", "mg/g", "Albumin/Creatinine [Mass Ratio] in Urine"),
    40: ("3084-1", "mg/dL", "Urate [Mass/volume] in Serum or Plasma"),
    41: ("1742-6", "U/L", "Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma"),
    42: ("1920-8", "U/L", "Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma"),
    43: ("1975-2", "mg/dL", "Bilirubin.total [Mass/volume] in Serum or Plasma"),
    44: ("1751-7", "g/dL", "Albumin [Mass/volume] in Serum or Plasma"),
    45: ("6768-6", "U/L", "Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma"),
    46: ("3016-3", "m[IU]/L", "Thyrotropin [Units/volume] in Serum or Plasma"),
    47: ("3024-7", "ng/dL", "Thyroxine (T4) free [Mass/volume] in Serum or Plasma"),
    48: ("1988-5", "mg/L", "C reactive protein [Mass/volume] in Serum or Plasma"),
}
VITAL_SIGNS = {1, 2, 3, 4}          # FHIR "vital-signs" category; the rest are "laboratory"
BY_LOINC = {code: tid for tid, (code, _, _) in LOINC.items()}
# other LOINC codes that mean the same measurement in the same unit, accepted when importing
LOINC_ALIASES = {"17856-6": 6, "2089-1": 34, "18262-6": 34, "2947-0": 28, "6298-4": 29, "2069-3": 30, "11580-8": 46}

LOINC_RE = re.compile(r"^(\d{1,7})-(\d)$")


def loinc_check_digit(base):
    """LOINC's mod-10 check digit (the Luhn method) for the digits before the dash."""
    total = 0
    for i, ch in enumerate(reversed(base)):
        d = int(ch)
        if i % 2 == 0:          # the rightmost digit is doubled, then every second one
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def loinc_ok(code):
    m = LOINC_RE.match(code or "")
    return bool(m) and loinc_check_digit(m.group(1)) == m.group(2)


def test_for_loinc(code):
    """Our test_id for a LOINC code from someone else's data, or None."""
    code = (code or "").strip()
    if code in BY_LOINC:
        return BY_LOINC[code]
    return LOINC_ALIASES.get(code)

# ---------------------------------------------------------------- ICD-10 (WHO)

# (code, name): common conditions in Indian primary care. Names are written so that the app's
# condition groups (logic.condition_flags) still recognise them.
ICD10 = [
    ("E11", "Type 2 diabetes mellitus"),
    ("E10", "Type 1 diabetes mellitus"),
    ("R73.0", "Prediabetes (abnormal glucose tolerance)"),
    ("O24.4", "Gestational diabetes"),
    ("I10", "Hypertension (high blood pressure)"),
    ("E78.0", "High cholesterol (pure hypercholesterolaemia)"),
    ("E78.5", "Hyperlipidaemia (high cholesterol or triglycerides)"),
    ("E66.9", "Obesity"),
    ("E03.9", "Hypothyroidism (underactive thyroid)"),
    ("E05.9", "Hyperthyroidism (overactive thyroid)"),
    ("I25.9", "Coronary heart disease (chronic ischaemic heart disease)"),
    ("I21.9", "Heart attack (acute myocardial infarction)"),
    ("I48.9", "Atrial fibrillation"),
    ("I50.9", "Heart failure"),
    ("I64", "Stroke"),
    ("N18.9", "Chronic kidney disease"),
    ("K76.0", "Fatty liver disease"),
    ("K21.9", "Acid reflux (GERD)"),
    ("K29.7", "Gastritis"),
    ("K58.9", "Irritable bowel syndrome (without diarrhoea)"),
    ("D50.9", "Iron deficiency anaemia"),
    ("D64.9", "Anaemia"),
    ("E55.9", "Vitamin D deficiency"),
    ("D51.9", "Vitamin B12 deficiency anaemia"),
    ("M10.9", "Gout"),
    ("M81.9", "Osteoporosis"),
    ("M17.9", "Osteoarthritis of the knee"),
    ("M06.9", "Rheumatoid arthritis"),
    ("M54.5", "Low back pain"),
    ("J45.9", "Asthma"),
    ("J44.9", "COPD (chronic obstructive pulmonary disease)"),
    ("J30.4", "Allergic rhinitis"),
    ("A16.9", "Tuberculosis (lungs or airways)"),
    ("B18.1", "Chronic hepatitis B"),
    ("F32.9", "Depression"),
    ("F41.1", "Generalised anxiety disorder"),
    ("G43.9", "Migraine"),
    ("G40.9", "Epilepsy"),
    ("E28.2", "Polycystic ovary syndrome (PCOS)"),
    ("L40.9", "Psoriasis"),
    ("L20.9", "Atopic dermatitis (eczema)"),
    ("H40.9", "Glaucoma"),
    ("H25.9", "Cataract (age-related)"),
]
ICD10_NAMES = dict(ICD10)
ICD10_RE = re.compile(r"^[A-TV-Z][0-9]{2}(\.[0-9]{1,2})?$")     # U codes are WHO's emergency use: not offered


def icd10_ok(code):
    return bool(ICD10_RE.match(code or ""))


def clean_icd10(text):
    """(code or None, error or None) from a form value: 'e11', ' I10 ' are fine; unknown codes are refused."""
    code = (text or "").strip().upper()
    if not code:
        return None, None
    if not icd10_ok(code):
        return None, "That is not an ICD-10 code (like E11 or I10)."
    if code not in ICD10_NAMES:
        return None, "Choose a code from the list."
    return code, None


def suggest_icd10(name):
    """The code for a condition name that exactly matches a listed name (case and spacing ignored)."""
    norm = " ".join((name or "").split()).casefold()
    for code, label in ICD10:
        if label.casefold() == norm:
            return code
    return None
