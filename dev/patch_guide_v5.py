"""One-off: adds version 5.0 to dev/guide_template.md and dev/build_guide.py (kept in dev/ like the other build scripts)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def edit(path, pairs):
    p = os.path.join(HERE, path)
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:80])
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8").write(s)


V5 = '''### Version 5.0 (latest): everything left, in one plan

You asked for all the remaining changes in one large plan (`PLAN_v5.md`), built without stopping for approval.

- **Blood pressure as one entry** (type `120/80`) and a **unit menu**: glucose, cholesterol and the other tests the PDF reader can
  convert can be typed in mmol/L (or µmol/L, g/L...) and are converted, with a note.
- **Private records:** conditions, medicines and documents can be marked private. Hospitals see them only when the patient ticks "also
  show records I marked private" while approving; emergency access and share links never show them.
- **Hospital lab view:** a trend line for each test, and a **"Used, no repeat test"** button that counts repeat tests avoided (a pilot measure).
- **Family profiles and children's lockers** (agenda change 9): a parent adds a child (under 18), switches to the child's record from
  the Family page (a bar at the top says whose record is open), and the child has their own MediLocker number; hospital requests for
  the child come to the parent. The parent's consent is recorded for the child. Adult ranges and check-up plans are not used for children.
  **At 18** the parent makes a one-time handover code, and the young person claims the profile at `/claim` with their own password.
- **Share with a doctor or carer:** a read-only link for 1, 7 or 30 days to the chosen sections, with an optional PIN; every opening is
  listed, and the link can be ended at any time. Only a keyed hash of the link is stored; 5 wrong PINs end it.
- **Document vault:** prescriptions, discharge summaries, scans and vaccination cards (PDF, JPG, PNG up to 6 MB), recognised by their
  content, **stored encrypted** in the database, downloaded as attachments only. Hospitals see them in a new "documents" section
  (logged); they appear in the FHIR file as DocumentReference.
- **Phone health apps:** import an Apple Health export (zip) or a CSV: steps, weight, sleep, blood pressure, resting heart rate. A preview
  comes first, and nothing you typed is overwritten. The XML is read with `defusedxml`.
- **Medicines:** dose times (morning, afternoon, evening, night), a printable weekly **medicine chart**, and **today's doses** on the
  dashboard with tick boxes and a 7-day adherence figure.
- **Anonymised statistics:** `python public_stats.py --html stats.html` gives counts and percentages by age band and sex (condition
  groups by ICD-10 chapter, high HbA1c, blood pressure and LDL, MediLocker use), hiding any number under 5.
- **Pilot (phase 4):** a *Pilot measures* page for hospital admins, the **pilot kit** (`pilot/`: go-live checklist, clinic onboarding,
  staff guide, desk consent script in English and Hindi, evaluation plan) and a printable **patient leaflet** (`/leaflet`).
- **Hindi (हिन्दी):** a language switch in the footer; the menu, log-in, registration, sign-in code, MediLocker page, data rights and the
  full privacy notice are in Hindi. Other pages stay in English. The privacy notice is now version 2, so everyone sees it once more.
- Database: 5 new tables (32 in all), new columns, upgrade `sql/09_upgrade_v5.sql`. New files: `family.py`, `documents.py`, `sharing.py`,
  `health_import.py`, `phone_import.py`, `public_stats.py`, `i18n.py`, `pilot/`, 11 templates, `tests/test_v5.py`. New package: `defusedxml`.
- Tests: 121 unit tests, 527 scenario checks, 445 attack checks with no findings, on SQLite and MySQL 8.

'''

edit("guide_template.md", [
    ("# Health Portfolio App: Complete Project Reference (version 4.2: MediLocker, standards)",
     "# Health Portfolio App: Complete Project Reference (version 5.0: MediLocker, family, documents, pilot)"),
    ("### Version 4.2 (latest): MediLocker phase 3, health data standards\n", V5 + "### Version 4.2: MediLocker phase 3, health data standards\n"),
    ('''├── fhir_export.py           FHIR R4: builds a Bundle from the record; reads lab values from one (no database)
''', '''├── fhir_export.py           FHIR R4: builds a Bundle from the record; reads lab values from one (no database)
├── family.py                family profiles, children's lockers, handover at 18 (/family, /claim)
├── documents.py             the document vault: files stored encrypted (/documents)
├── sharing.py               read-only links for a doctor or carer (/share, /s/<link>)
├── health_import.py         reads Apple Health exports and CSV files (no database)
├── phone_import.py          phone import page, medicine chart, today's doses
├── public_stats.py          operator: anonymised statistics (small numbers hidden)
├── i18n.py                  English and Hindi text for the patient pages
├── pilot/                   the pilot kit: checklist, onboarding, staff guide, consent script, evaluation plan
'''),
    ('''│   └── 08_upgrade_standards.sql version 4.1 → 4.2: ICD-10, ABHA address, HPR ID''',
     '''│   ├── 08_upgrade_standards.sql version 4.1 → 4.2: ICD-10, ABHA address, HPR ID
│   └── 09_upgrade_v5.sql        version 4.2 → 5.0: family, private records, sharing, documents, doses'''),
    ('''│   ├── login_code.html  two_step.html  privacy.html  notice_update.html  rights.html   (version 4.1)
''', '''│   ├── login_code.html  two_step.html  privacy.html  notice_update.html  rights.html   (version 4.1)
│   ├── family.html  claim.html  documents.html  share.html  share_pin.html  share_view.html
│   ├── phone_import.html  medicine_chart.html  leaflet.html  privacy_hi.html      (version 5.0)
'''),
    ('''request.html  patient.html  emergency.html  staff.html  reviews.html  terms.html   (hospital staff)''',
     '''request.html  patient.html  emergency.html  staff.html  reviews.html  terms.html  pilot.html   (hospital staff)'''),
    ('''    ├── test_privacy.py
    └── test_standards.py''', '''    ├── test_privacy.py
    ├── test_standards.py
    └── test_v5.py'''),
    ("│   ├── 01_schema.sql            all 27 tables (new computer)", "│   ├── 01_schema.sql            all 32 tables (new computer)"),
    ('''**A0000. You have the database from version 4.1.**''', '''**A00000. You have the database from version 4.2.** Make an encrypted backup and run `09_upgrade_v5.sql` once:

```
python ../dev/backup_db.py --name before_v5
mysql -u root -p < sql/09_upgrade_v5.sql
```

Everyone sees the privacy notice (version 2) once at their next login.

**A0000. You have the database from version 4.1.**'''),
    ('''mysql -u root -p < sql/08_upgrade_standards.sql
```
''', '''mysql -u root -p < sql/08_upgrade_standards.sql
```

Then A00000.
'''),
    ("### 5.1 Tables (27)", "### 5.1 Tables (32)"),
    ('''| `user_sessions` | signed-in browsers | hashed session id; logout deletes the row |''',
     '''| `user_sessions` | signed-in browsers | hashed session id; logout deletes the row |
| `share_links`, `share_views` | read-only links for a doctor or carer, and each opening (5.0) | keyed hash of the link; label encrypted; expiry, PIN, revoked |
| `documents` | the document vault | file content encrypted (MEDIUMBLOB); title encrypted; type checked from the content |
| `dose_log` | doses ticked as taken | `UNIQUE (medication_id, day, slot)` |
| `result_reuse` | pilot measure: a result used instead of a repeat test | `UNIQUE (request_id, test_id)` |'''),
    ('''staff`. LOINC codes are not a column: they live in `standards.py`, so there is one place to change them.''',
     '''staff`. LOINC codes are not a column: they live in `standards.py`, so there is one place to change them. New in version 5.0:
`managed_by`, `handover_hash`, `handover_expires` on `users` (children's profiles); `is_sensitive` on `conditions` and `medications`;
`dose_times` on `medications`; `given_by_user_id` on `consent_records`.'''),
    ('''### 5.11 Useful queries''', '''### 5.11 `sql/09_upgrade_v5.sql`

@@FILE sql/09_upgrade_v5.sql sql@@

### 5.12 Useful queries'''),
    ('''### 6.22 `requirements.txt` and `.gitignore`''', '''### 6.22 `family.py` (family profiles and children's lockers)

While a parent looks after a child, `login_required` puts the child's row in `g.user` (so every page shows the child's record) and keeps
the parent in `g.owner`; the account pages in `OWNER_ENDPOINTS` always stay the parent's. A child's profile has a random, unknown
password and the log-in refuses `managed_by` rows, so it can't sign in. The handover code is stored as a keyed hash.

@@FILE family.py python@@

### 6.23 `documents.py` (document vault)

@@FILE documents.py python@@

### 6.24 `sharing.py` (share links)

@@FILE sharing.py python@@

### 6.25 `health_import.py` and `phone_import.py` (phone apps, medicines)

@@FILE health_import.py python@@

@@FILE phone_import.py python@@

### 6.26 `public_stats.py` (anonymised statistics)

@@FILE public_stats.py python@@

### 6.27 `i18n.py` (English and Hindi)

@@FILE i18n.py python@@

### 6.28 The pilot kit (`pilot/`)

@@FILE pilot/README.md markdown@@

@@FILE pilot/go_live_checklist.md markdown@@

@@FILE pilot/clinic_onboarding.md markdown@@

@@FILE pilot/staff_quick_guide.md markdown@@

@@FILE pilot/desk_consent_script.md markdown@@

@@FILE pilot/evaluation_plan.md markdown@@

### 6.29 `requirements.txt` and `.gitignore`'''),
    ("Expect `Ran 110 tests ... OK`", "Expect `Ran 121 tests ... OK`"),
    ('''11 in `test_standards.py` (and `test_locker_logic.py` now 16);''',
     '''11 in `test_standards.py`, 11 in `test_v5.py` (and `test_locker_logic.py` now 16);'''),
    ('''`python dev/e2e.py` (440 checks) and `python dev/attack_suite.py` (355 checks).''',
     '''`python dev/e2e.py` (527 checks) and `python dev/attack_suite.py` (445 checks).'''),
    ('''@@FILE tests/test_standards.py python@@
''', '''@@FILE tests/test_standards.py python@@

`tests/test_v5.py` checks the Apple Health and CSV readers (steps added up, pounds to kg, time asleep only, bad and hostile files),
120/80 and the unit menu, trend lines, document types from their first bytes, small-number hiding in the statistics, and Hindi:

@@FILE tests/test_v5.py python@@
'''),
    ('''| Standards | MediLocker → a request → "consent record (ABDM format)" | JSON with purpose CAREMGT, the hiTypes and the expiry |''',
     '''| Standards | MediLocker → a request → "consent record (ABDM format)" | JSON with purpose CAREMGT, the hiTypes and the expiry |
| Version 5 | Results → Add one result: Systolic, `130/85` | Both blood pressure values are saved |
| Version 5 | My record → mark a condition Private; a hospital opens history | Hidden, unless the approval ticked "also show records I marked private" |
| Version 5 | Profile → Family → add a child; switch to the child | A bar says whose record is open; the child has a MediLocker number |
| Version 5 | MediLocker → Share with a doctor or carer → make a link, open it in a private window | Read-only sections; the Share page counts the opening |
| Version 5 | My record → Documents → upload a PDF | Stored encrypted; downloads unchanged; a hospital sees it only with "documents" |
| Version 5 | Lifestyle → Import from a phone app → an Apple Health `export.zip` | A preview, then empty days filled in |
| Version 5 | Add a medicine with Morning ticked; open the dashboard | "Today's medicines" with Mark taken |
| Version 5 | Footer → हिन्दी | Menu, log-in, MediLocker and the privacy notice in Hindi |
| Version 5 | `/hospital/pilot` as `demo_admin`; `python public_stats.py` | Pilot counts; an anonymised report with "<5" for small numbers |'''),
    ('''- **Limits to state honestly:**''', '''- **Family profiles (5.0):** one login, several records: the session holds who is being looked after, and every request checks the
  child still belongs to the parent and is under 18. At 18 the young person takes over with a one-time code, so a parent can't keep an
  adult's record. Children's results show "no range" because the app's ranges are for adults.
- **Sharing safely (5.0):** a share link is a bearer token, so it expires, can be ended, can need a PIN, is stored only as a keyed hash,
  never shows private records, and every opening is listed for the patient.
- **Files are the riskiest input (5.0):** uploads are recognised by their first bytes, not their name, stored encrypted, and only ever
  downloaded as attachments with a sandboxing Content-Security-Policy, so a disguised web page can't run.
- **Anonymised is not just "no names" (5.0):** small groups can identify people, so every count under 5 is hidden.
- **Limits to state honestly:**'''),
    ('''| 2 | Blood pressure as one entry (120/80) | Systolic and diastolic saved together |
| 3 | Unit choice on the form (mmol/L or mg/dL) | Automatic conversion instead of a warning |''',
     '''| 2 | ~~Blood pressure as one entry (120/80)~~ | Done in version 5.0 |
| 3 | ~~Unit choice on the form (mmol/L or mg/dL)~~ | Done in version 5.0 (the PDF reader's conversions) |'''),
    ('''| 10 | Share with a doctor or carer; family profiles | Time-limited read-only links; one login caring for several people |''',
     '''| 10 | ~~Share with a doctor or carer; family profiles~~ | Done in version 5.0 (share links, family profiles, children's lockers, handover at 18) |'''),
    ('''| 15 | MediLocker phase 4 | Pilot with one clinic, ABDM certification, anonymised dashboards for health departments; children's lockers with family profiles |''',
     '''| 15 | MediLocker phase 4 | Prepared in version 5.0 (pilot kit, pilot measures, anonymised statistics, children's lockers). Still to do: the actual pilot, ABDM certification |
| 16 | Later | OCR for scanned reports (needs Tesseract), SMS and push notifications (paid or need hosting), more pages in Hindi and other Indian languages, PM-JAY links |'''),
])

edit("build_guide.py", [
    ('''         "login_code.html", "two_step.html", "privacy.html", "notice_update.html", "rights.html",''',
     '''         "login_code.html", "two_step.html", "privacy.html", "notice_update.html", "rights.html",
         "family.html", "claim.html", "documents.html", "share.html", "share_pin.html", "share_view.html",
         "phone_import.html", "medicine_chart.html", "leaflet.html", "privacy_hi.html",'''),
    ('''"hospital/staff.html", "hospital/reviews.html", "hospital/terms.html"]''',
     '''"hospital/staff.html", "hospital/reviews.html", "hospital/terms.html", "hospital/pilot.html"]'''),
])
print("guide and build order updated")
