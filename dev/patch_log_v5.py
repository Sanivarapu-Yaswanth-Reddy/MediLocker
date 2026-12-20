"""One-off: version 5.0 entry and current state in PROGRESS_LOG.md."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = os.path.join(ROOT, "PROGRESS_LOG.md")
s = open(p, encoding="utf-8").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)


rep("## Current state (7 Dec 2026, version 4.2)", "## Current state (7 Dec 2026, version 5.0)")
rep("| Version | 4.2: MediLocker phase 3, standards (on top of 4.1 safe to host, 4.0 MediLocker phase 1 and 3.2, agenda changes 2–8) |",
    "| Version | 5.0: everything left in one plan (`PLAN_v5.md`), on top of 4.2 standards, 4.1 safe to host, 4.0 MediLocker phase 1 and 3.2 |")
rep("| Unit tests | 110 / 110 pass (`test_logic.py` 38, `test_report_reader.py` 14, `test_reminders.py` 8, `test_locker_logic.py` 16, `test_fieldcrypt.py` 10, `test_twofactor.py` 7, `test_privacy.py` 6, `test_standards.py` 11) |",
    "| Unit tests | 121 / 121 pass (`test_logic.py` 38, `test_report_reader.py` 14, `test_reminders.py` 8, `test_locker_logic.py` 16, `test_fieldcrypt.py` 10, `test_twofactor.py` 7, `test_privacy.py` 6, `test_standards.py` 11, `test_v5.py` 11) |")
rep("| Scenario tests | 440 / 440 pass on SQLite (`dev/e2e.py`) and on a throwaway MySQL 8 database (7 Dec); every FHIR file they make is validated |",
    "| Scenario tests | 527 / 527 pass on SQLite (`dev/e2e.py`) and on a throwaway MySQL 8 database (7 Dec); every FHIR file they make is validated |")
rep("| Security tests | `dev/attack_suite.py`: 355 checks, 0 findings (SQLite; 349 on MySQL).",
    "| Security tests | `dev/attack_suite.py`: 445 checks, 0 findings (SQLite; 439 on MySQL).")
rep("| Your database | `healthcare` upgraded to version 4.2 (27 tables, 4 new columns) on 7 Dec;",
    "| Your database | `healthcare` upgraded to version 5.0 (32 tables) on 7 Dec;")
rep("latest `healthcare_before_standards_2026-12-07.sql.enc`);", "latest `healthcare_before_v5_2026-12-07.sql.enc`);")
rep("| Shareable copy | `Health_Portfolio_App.zip` (474 KB, 96 files).", "| Shareable copy | `Health_Portfolio_App.zip` (579 KB, 122 files, includes `pilot/`).")
rep("| Guide | `Health_Portfolio_Project.md` (15,280 lines), built from `dev/guide_template.md`; section 1 explains 4.2, 4.1 and 4.0,",
    "| Guide | `Health_Portfolio_Project.md` (17,852 lines), built from `dev/guide_template.md`; section 1 explains 5.0, 4.2, 4.1 and 4.0,")
rep("segno (4.0, QR codes), cryptography (4.1); all installed.", "segno (4.0, QR codes), cryptography (4.1), defusedxml (5.0); all installed.")
rep("| MediLocker review | Published page re-scored for 4.2: 29 of 44 needs met, 9 partly, 6 missing (4.1: 28 / 8 / 8; 4.0: 26 / 9 / 9; first review 5 / 5 / 34) |",
    "| MediLocker review | Published page re-scored for 5.0: 35 of 44 needs met, 8 partly, 1 missing (4.2: 29 / 9 / 6; 4.1: 28 / 8 / 8; 4.0: 26 / 9 / 9; first review 5 / 5 / 34) |")
rep("- MediLocker phases 1 (v4.0), 2 (v4.1) and 3 (v4.2, standards) done. Next: the live ABDM sandbox (needs an organisation to register with NHA for a client ID and secret; steps in guide roadmap 14a), then phase 4 pilot;",
    "- Version 5.0 done: all remaining roadmap items that are free and need no hosting (family profiles, children's lockers, sharing, documents, phone import, doses, statistics, pilot kit, Hindi). What is left needs you or money: hosting (on hold), the live ABDM sandbox (NHA credentials), an outside security test, a legal review, the real pilot, SMS/push (paid), OCR (needs Tesseract installed);")
rep("│  ├─ standards.py, fhir_export.py      4.2: LOINC/UCUM/ICD-10/ABDM codes; FHIR R4 export and import (no database)\n",
    "│  ├─ standards.py, fhir_export.py      4.2: LOINC/UCUM/ICD-10/ABDM codes; FHIR R4 export and import (no database)\n"
    "│  ├─ family.py, documents.py, sharing.py, phone_import.py   5.0: family/children, document vault, share links, phone import + doses\n"
    "│  ├─ health_import.py, public_stats.py, i18n.py             5.0: Apple Health/CSV reader, anonymised statistics, Hindi\n"
    "│  ├─ pilot/                            5.0: pilot kit (go-live checklist, onboarding, staff guide, consent script, evaluation plan)\n")
rep("│  ├─ sql/08_upgrade_standards.sql      version 4.2: ICD-10 codes, ABHA address, HPR ID\n",
    "│  ├─ sql/08_upgrade_standards.sql      version 4.2: ICD-10 codes, ABHA address, HPR ID\n"
    "│  ├─ sql/09_upgrade_v5.sql             version 5.0: family, private records, share links, documents, doses, reuse\n")
rep("├─ PROGRESS_LOG.md                      this file\n", "├─ PROGRESS_LOG.md                      this file\n├─ PLAN_v5.md                          the single large plan for version 5.0\n")
rep("### 7 Dec 2026: version 4.2, MediLocker phase 3: health data standards (you said: go ahead without plan approvals)",
    '''### 7 Dec 2026: version 5.0, all remaining changes in one plan (`PLAN_v5.md`, built without stopping for approval)
- Results: blood pressure typed once as 120/80; a unit menu converts mmol/L, µmol/L, g/L... with the PDF reader's factors.
- Private records (conditions, medicines, documents): hidden from hospitals unless the patient ticks "also show records I marked private" when approving; never in emergency access or share links.
- Hospital lab view: trend lines, and "Used, no repeat test" (pilot measure, `result_reuse`).
- Family profiles (`family.py`): children's profiles with their own MediLocker number, parent consent recorded, parent as guardian, "looking after" bar, no adult ranges or check-up plans; at 18 a one-time handover code and `/claim`.
- Share links (`sharing.py`): read-only, 1/7/30 days, optional PIN (5 tries), keyed hash stored, openings listed, can be ended.
- Document vault (`documents.py`): PDF/JPG/PNG by content, 6 MB, encrypted in the database, attachment-only downloads; hospital "documents" section (logged); FHIR DocumentReference.
- Phone import (`health_import.py`, `phone_import.py`): Apple Health zip or CSV, preview, fills empty days only; `defusedxml`. Medicine dose times, printable chart, today's doses with 7-day adherence.
- `public_stats.py` (counts by age band and sex, small numbers hidden); hospital Pilot measures page; pilot kit in `pilot/`; patient leaflet `/leaflet`.
- Hindi: footer language switch, Hindi for the menu, log-in, registration, sign-in code, MediLocker page, data rights and the full privacy notice (now version 2, so everyone sees it once).
- Fixed along the way: a template variable clash (the share list was hidden by the menu's own variable), a children's dashboard reminder about recovery codes, and the account delete code is now one shared function.
- Database: `sql/09_upgrade_v5.sql` (5 tables, 32 in all); rehearsed on a restored copy, then applied to `healthcare` after an encrypted backup.
- Tests: 121 unit, 527 scenario (SQLite and MySQL), 445 attack checks with 0 findings; bandit 0 high (XML warnings fixed); pip-audit clean; browser check of the family bar, Hindi MediLocker page and the share page.
- Guide, README, SECURITY.md, zip rebuilt; MediLocker Review re-scored 35 / 8 / 1 and republished.

### 7 Dec 2026: version 4.2, MediLocker phase 3: health data standards (you said: go ahead without plan approvals)''')
open(p, "w", encoding="utf-8").write(s)
print("log updated")
