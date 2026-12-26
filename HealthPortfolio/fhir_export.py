"""FHIR R4 (version 4.2): the app's data in the international format hospitals and ABDM use.

build_bundle() turns plain Python data (dicts from the database, already decrypted) into one FHIR
Bundle of type "collection": a Patient, an Observation per result (LOINC code, UCUM unit, reference
range, low/normal/high), Conditions (WHO ICD-10), AllergyIntolerances, MedicationStatements and
DocumentReferences. Each resource names the matching profile of the
NRCeS FHIR Implementation Guide for ABDM in meta.profile.

read_observations() goes the other way for imports: from someone else's FHIR Bundle, the lab values
whose LOINC code the app knows.

No Flask and no database here, so it is easy to test.
"""
import uuid
from datetime import date, datetime
from decimal import Decimal

import standards as STD

NRCES = "https://nrces.in/ndhm/fhir/r4/StructureDefinition/"
LOINC_SYSTEM = "http://loinc.org"
UCUM_SYSTEM = "http://unitsofmeasure.org"
ICD10_SYSTEM = "http://hl7.org/fhir/sid/icd-10"
SNOMED_SYSTEM = "http://snomed.info/sct"
OBS_CATEGORY = "http://terminology.hl7.org/CodeSystem/observation-category"
INTERPRETATION = "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation"
CLINICAL_STATUS = "http://terminology.hl7.org/CodeSystem/condition-clinical"
ALLERGY_STATUS = "http://terminology.hl7.org/CodeSystem/allergyintolerance-clinical"
ID_TYPE = "http://terminology.hl7.org/CodeSystem/v2-0203"
RECORD_ID = "urn:health-portfolio:user"
INTERP = {"LOW": ("L", "Low"), "NORMAL": ("N", "Normal"), "HIGH": ("H", "High")}


def _id(seed=None):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, seed)) if seed else str(uuid.uuid4())


def _ref(rid):
    return {"reference": f"urn:uuid:{rid}"}


def _day(d):
    """FHIR date or dateTime. A time needs a time zone in FHIR, so local times get this computer's."""
    if isinstance(d, datetime):
        return d.astimezone().isoformat(timespec="seconds")
    return d.isoformat() if isinstance(d, date) else (str(d) if d else None)


def _num(v):
    """A JSON number for a DECIMAL value, without float noise (5.40 -> 5.4)."""
    d = Decimal(str(v)).normalize()
    return int(d) if d == d.to_integral() else float(d)


def _clean(obj):
    """Drop empty values: FHIR does not allow empty strings, lists or objects."""
    if isinstance(obj, dict):
        out = {k: _clean(v) for k, v in obj.items()}
        return {k: v for k, v in out.items() if v not in (None, "", [], {})}
    if isinstance(obj, list):
        return [x for x in (_clean(v) for v in obj) if x not in (None, "", [], {})]
    return obj


def patient_resource(pid, p):
    ids = [{"type": {"coding": [{"system": ID_TYPE, "code": "MR", "display": "Medical record number"}]},
            "system": RECORD_ID, "value": str(p.get("user_id") or "")}]
    return {"resourceType": "Patient", "id": pid, "meta": {"profile": [NRCES + "Patient"]},
            "identifier": ids, "name": [{"text": p["name"]}],
            "gender": {"MALE": "male", "FEMALE": "female", "OTHER": "other"}.get((p.get("gender") or "").upper(), "unknown"),
            "birthDate": _day(p.get("date_of_birth"))}


def observation_resource(oid, pid, r):
    code, ucum, long_name = STD.LOINC[r["test_id"]]
    obs = {"resourceType": "Observation", "id": oid, "meta": {"profile": [NRCES + "Observation"]},
           "status": "final",
           "category": [{"coding": [{"system": OBS_CATEGORY,
                                     "code": "vital-signs" if r["test_id"] in STD.VITAL_SIGNS else "laboratory"}]}],
           "code": {"coding": [{"system": LOINC_SYSTEM, "code": code, "display": long_name}], "text": r["test_name"]},
           "subject": _ref(pid), "effectiveDateTime": _day(r["test_date"]),
           "valueQuantity": {"value": _num(r["val"]), "unit": r["unit"], "system": UCUM_SYSTEM, "code": ucum}}
    if r.get("status") in INTERP:
        c, display = INTERP[r["status"]]
        obs["interpretation"] = [{"coding": [{"system": INTERPRETATION, "code": c, "display": display}]}]
    low, high = r.get("low"), r.get("high")
    if low is not None or high is not None:
        rr = {}
        if low is not None:
            rr["low"] = {"value": _num(low), "unit": r["unit"], "system": UCUM_SYSTEM, "code": ucum}
        if high is not None:
            rr["high"] = {"value": _num(high), "unit": r["unit"], "system": UCUM_SYSTEM, "code": ucum}
        obs["referenceRange"] = [rr]
    if r.get("remarks"):
        obs["note"] = [{"text": r["remarks"]}]
    return obs


def condition_resource(cid, pid, c):
    coding = []
    if c.get("icd10_code"):
        coding.append({"system": ICD10_SYSTEM, "code": c["icd10_code"], "display": STD.ICD10_NAMES.get(c["icd10_code"])})
    active = c.get("is_active", True)
    return {"resourceType": "Condition", "id": cid, "meta": {"profile": [NRCES + "Condition"]},
            "clinicalStatus": {"coding": [{"system": CLINICAL_STATUS, "code": "active" if active else "resolved"}]},
            "code": {"coding": coding, "text": c["name"]}, "subject": _ref(pid),
            "onsetDateTime": _day(c.get("diagnosed_on")), "note": [{"text": c["notes"]}] if c.get("notes") else None}


def allergy_resource(aid, pid, a):
    res = {"resourceType": "AllergyIntolerance", "id": aid, "meta": {"profile": [NRCES + "AllergyIntolerance"]},
           "clinicalStatus": {"coding": [{"system": ALLERGY_STATUS, "code": "active"}]},
           "code": {"text": a["substance"]}, "patient": _ref(pid)}
    sev = (a.get("severity") or "").lower()
    if a.get("reaction") or sev:
        res["reaction"] = [{"manifestation": [{"text": a.get("reaction") or "Reaction not described"}],
                            "severity": sev if sev in ("mild", "moderate", "severe") else None}]
    return res


def medication_resource(mid, pid, m, today):
    current = m.get("end_date") is None or m["end_date"] > today
    dose = " ".join(x for x in (m.get("dose"), m.get("how_often")) if x)
    return {"resourceType": "MedicationStatement", "id": mid, "meta": {"profile": [NRCES + "MedicationStatement"]},
            "status": "active" if current else "completed",
            "medicationCodeableConcept": {"text": m["name"]}, "subject": _ref(pid),
            "effectivePeriod": {"start": _day(m.get("start_date")), "end": _day(m.get("end_date"))},
            "reasonCode": [{"text": m["reason"]}] if m.get("reason") else None,
            "dosage": [{"text": dose}] if dose else None}


def document_resource(did, pid, d):
    """A DocumentReference: what the document is, without the file itself (version 5.0)."""
    return {"resourceType": "DocumentReference", "id": did, "meta": {"profile": [NRCES + "DocumentReference"]},
            "status": "current", "type": {"text": d.get("category_text") or d.get("category")}, "subject": _ref(pid),
            "date": _day(d.get("created_at")), "description": d.get("title"),
            "content": [{"attachment": {"contentType": d.get("mime"), "title": d.get("title"), "size": d.get("size_bytes"),
                                        "creation": _day(d.get("doc_date"))}}]}


def build_bundle(patient, results=(), conditions=(), allergies=(), meds=(), now=None, seed=None, documents=()):
    """One FHIR R4 Bundle (type collection). seed makes the ids repeatable (used in tests)."""
    now = now or datetime.now()
    counter = [0]

    def new_id(kind):
        counter[0] += 1
        return _id(f"{seed}/{kind}/{counter[0]}") if seed else _id()
    pid = new_id("patient")
    resources = [patient_resource(pid, patient)]
    for r in results:
        if r["test_id"] in STD.LOINC:
            resources.append(observation_resource(new_id("obs"), pid, r))
    for c in conditions:
        resources.append(condition_resource(new_id("cond"), pid, c))
    for a in allergies:
        resources.append(allergy_resource(new_id("allergy"), pid, a))
    today = now.date()
    for m in meds:
        resources.append(medication_resource(new_id("med"), pid, m, today))
    for d in documents:
        resources.append(document_resource(new_id("doc"), pid, d))
    bundle = {"resourceType": "Bundle", "id": new_id("bundle"),
              "meta": {"lastUpdated": now.astimezone().isoformat(timespec="seconds")},
              "identifier": {"system": "urn:health-portfolio:export", "value": new_id("export")},
              "type": "collection", "timestamp": now.astimezone().isoformat(timespec="seconds"),
              "entry": [{"fullUrl": f"urn:uuid:{res['id']}", "resource": _clean(res)} for res in resources]}
    return bundle

# ---------------------------------------------------------------- import


def read_observations(bundle):
    """(values, skipped) from a FHIR Bundle or a single Observation:
    values = {test_id: (value, date or None, text)} for codes the app knows (the newest per test),
    skipped = [description] for observations it can't use."""
    if not isinstance(bundle, dict):
        return {}, ["The file is not a FHIR resource."]
    if bundle.get("resourceType") == "Observation":
        entries = [bundle]
    elif bundle.get("resourceType") == "Bundle":
        entries = [e.get("resource") for e in bundle.get("entry") or [] if isinstance(e, dict)]
    else:
        return {}, [f"Expected a Bundle or Observation, found {bundle.get('resourceType')!r}."]
    values, skipped = {}, []
    for res in entries:
        if not isinstance(res, dict) or res.get("resourceType") != "Observation":
            continue
        name = (res.get("code") or {}).get("text") or "an observation"
        codes = [c.get("code") for c in (res.get("code") or {}).get("coding") or []
                 if isinstance(c, dict) and c.get("system") == LOINC_SYSTEM]
        tid = next((STD.test_for_loinc(c) for c in codes if STD.test_for_loinc(c)), None)
        q = res.get("valueQuantity") or {}
        if tid is None:
            skipped.append(f"{name}: its LOINC code ({', '.join(codes) or 'none'}) is not one of the app's tests")
            continue
        if res.get("status") in ("entered-in-error", "cancelled"):
            skipped.append(f"{name}: marked {res['status']}")
            continue
        want = STD.LOINC[tid][1]
        if q.get("value") is None or (q.get("code") and q["code"] != want):
            skipped.append(f"{name}: no value in {want}" + (f" (it is in {q.get('code')})" if q.get("code") else ""))
            continue
        when = (res.get("effectiveDateTime") or "")[:10] or None
        old = values.get(tid)
        if old is None or (when or "") > (old[1] or ""):
            values[tid] = (str(q["value"]), when, name)
    return values, skipped
