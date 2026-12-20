"""Checks a FHIR Bundle made by the app against the FHIR data model (version 4.2). A developer tool.

    pip install "fhir.resources>=8"            (once; free, developer only, not in requirements.txt)
    python dev/validate_fhir.py FILE.json

It parses the Bundle with fhir.resources' R4B models (R4B is FHIR R4 with small fixes; every element
the app uses is the same in R4), so a wrong type, an unknown element, a bad date or a missing
required element is an error. It then checks the app's own rules: every reference points to an
entry of the Bundle, every Observation has a LOINC code and a UCUM unit, every Condition with a code
uses ICD-10. Exit code 0 means valid.
The HL7 validator (Java) can check the NRCeS ABDM profiles too: see the guide, section 9.
"""
import json
import sys


def problems_in(bundle):
    from fhir.resources.R4B.bundle import Bundle
    out = []
    try:
        Bundle.model_validate(bundle)
    except Exception as e:          # pydantic's ValidationError lists every problem
        out.append(f"FHIR model: {e}")
    urls = {e.get("fullUrl") for e in bundle.get("entry", [])}

    def walk(x, where):
        if isinstance(x, dict):
            ref = x.get("reference")
            if isinstance(ref, str) and ref.startswith("urn:uuid:") and ref not in urls:
                out.append(f"{where}: reference {ref} is not in the Bundle")
            for k, v in x.items():
                walk(v, f"{where}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{where}[{i}]")
    for i, e in enumerate(bundle.get("entry", [])):
        r = e.get("resource", {})
        walk(r, f"entry[{i}] {r.get('resourceType')}")
        if r.get("resourceType") == "Observation":
            if not any(c.get("system") == "http://loinc.org" for c in r.get("code", {}).get("coding", [])):
                out.append(f"entry[{i}] Observation has no LOINC code")
            if r.get("valueQuantity", {}).get("system") != "http://unitsofmeasure.org":
                out.append(f"entry[{i}] Observation value is not in UCUM")
        if r.get("resourceType") == "Condition":
            for c in r.get("code", {}).get("coding", []):
                if c.get("system") != "http://hl7.org/fhir/sid/icd-10":
                    out.append(f"entry[{i}] Condition coding is not ICD-10")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    b = json.load(open(sys.argv[1], encoding="utf-8"))
    found = problems_in(b)
    print(f"{len(b.get('entry', []))} resources; {len(found)} problem(s)")
    for p in found:
        print(" -", p)
    sys.exit(1 if found else 0)
