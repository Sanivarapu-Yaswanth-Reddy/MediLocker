"""Checks every code in HealthPortfolio/standards.py against public code lists (needs the internet).

    python dev/verify_codes.py                    LOINC online; ICD-10 against NLM's ICD-10-CM list
    python dev/verify_codes.py --who-pdf FILE     ICD-10 against WHO's own tabular list (ICD-10 Volume 1 PDF)

- LOINC: each code must exist in the US National Library of Medicine's LOINC search
  (clinicaltables.nlm.nih.gov, free, no key) with the same long name, and pass its check digit.
- ICD-10: each code must exist in NLM's ICD-10-CM list, either as a code or as the start of codes
  (ICD-10-CM is the US extension of WHO ICD-10; at 3-4 characters the two agree for these conditions).
Only code numbers are sent, nothing about any person.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "HealthPortfolio"))
import standards as S  # noqa: E402

BASE = "https://clinicaltables.nlm.nih.gov/api"


def get(path, **params):
    url = f"{BASE}/{path}?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "code-check"}), timeout=20) as r:
        return json.load(r)


def loinc_name(code):
    d = get("loinc_items/v3/search", terms=code, df="LOINC_NUM,LONG_COMMON_NAME", maxList=20)
    for num, name in d[3]:
        if num == code:
            return name
    return None


def icd_exists(code):
    d = get("icd10cm/v3/search", sf="code", terms=code, maxList=50)
    return any(c == code.replace(".", "") or c.replace(".", "").startswith(code.replace(".", "")) for c in d[1])


problems = []
for tid, (code, unit, name) in sorted(S.LOINC.items()):
    real = loinc_name(code)
    ok = S.loinc_ok(code) and real is not None and real.lower() == name.lower()
    print(("ok   " if ok else "FAIL ") + f"test {tid:>2}  {code:<8} {real}")
    if not ok:
        problems.append(f"LOINC {code} (test {tid}): app says {name!r}, LOINC says {real!r}")
for code, tid in S.LOINC_ALIASES.items():
    real = loinc_name(code)
    ok = S.loinc_ok(code) and real is not None
    print(("ok   " if ok else "FAIL ") + f"alias {code:<8} -> test {tid}: {real}")
    if not ok:
        problems.append(f"LOINC alias {code}: not found")


def who_titles(pdf):
    """{code: WHO title} for our codes, from the text of WHO's ICD-10 Volume 1 (read as data only)."""
    import re
    from pypdf import PdfReader
    want, found = {c for c, _ in S.ICD10}, {}
    for page in PdfReader(pdf).pages:
        text = page.extract_text() or ""
        for c in want - set(found):
            m = re.search(r"(?m)^\s*" + re.escape(c) + r"\s+([^\n]{3,90})", text)
            if m:
                found[c] = m.group(1).strip()
        if len(found) == len(want):
            break
    return found


who = who_titles(sys.argv[sys.argv.index("--who-pdf") + 1]) if "--who-pdf" in sys.argv else None
for code, name in S.ICD10:
    if who is not None:
        ok = S.icd10_ok(code) and code in who
        print(("ok   " if ok else "FAIL ") + f"ICD-10 {code:<6} {name:<50} WHO: {who.get(code)}")
    else:
        ok = S.icd10_ok(code) and icd_exists(code)
        print(("ok   " if ok else "FAIL ") + f"ICD-10 {code:<6} {name}")
    if not ok:
        problems.append(f"ICD-10 {code} ({name}) not found")

print(f"\n{len(problems)} problem(s)")
for p in problems:
    print(" -", p)
sys.exit(1 if problems else 0)
