# Health Portfolio App: Complete Project Reference (version 5.0 with design 6.0: MediLocker, family, documents, pilot)

Stack: **Python + Flask**, **HTML + CSS + a little JavaScript**, **MySQL** (`mysql.connector`). Small libraries: `pypdf` (lab report PDFs), `waitress` (server), `segno` (QR codes), `cryptography` (encryption).

Every file of the app already exists in the `HealthPortfolio` folder next to this guide, so there is nothing to copy and paste.
This guide explains the project and also contains each file, in case you need to look at one or rebuild the folder.
The first version of this guide is kept as `Health_Portfolio_Project_v1_original.md`.

---

## Contents

1. What changed in version 4 (and 3.x, 2.x)
2. What the app does
3. Folder structure
4. Setup: new computer, or upgrading your existing database
5. Database
6. Python files
7. HTML templates
8. CSS and JavaScript
9. Testing
10. Edge cases the app handles
11. Troubleshooting
12. Viva talking points
13. Roadmap

---

## 1. What changed in version 4

### 8 Dec 2026: the doctor report was removed

You asked to take the printable **Doctor report** (`/report`) out of the app and keep sharing and MediLocker. The page, its
template, its styles and every link to it (sidebar, Today, More, My record, Profile) are gone; `/report` now answers 404.
To show a doctor your record, use a **share link** (Share with a doctor) or approve the hospital's **MediLocker** request.
Mentions of the report further down describe earlier versions.

### Design 6.0: a calmer, clearer app

You asked for the best possible interface, built on Apple's design principles: purpose, agency, responsibility, familiarity,
flexibility, simplicity, craft and delight. Every page was restyled; nothing the app does was taken away.

- **Familiar navigation.** On a computer a **sidebar** groups everything (Today; Health; My record; MediLocker; Help) with your
  name, Family and Log out at the bottom. On a phone a **tab bar** at the bottom holds the five things used most (Today, Results,
  My record, MediLocker, More), like the apps people already know. **More** (`/more`, `templates/more.html`) is a grouped list of
  everything else, each row with a one-line explanation.
- **Purpose: "Today" first.** The dashboard opens with a greeting, a **ring** showing how many of your latest results are in range,
  and one sentence saying what to do next. Four large buttons cover the common jobs (add a lab report, read a report, add one result,
  log today), then *Needs attention*, *Coming up* and *Today's medicines*.
- **Simplicity.** One accent colour (teal), the system font, large titles, white cards on a soft grey background, segmented
  controls for tabs, grouped lists with chevrons. Buttons and fields are at least 44 px tall so they are easy to tap.
- **Responsibility and agency.** Status is never shown by colour alone (each badge has a word), privacy notes sit next to the
  choices they describe, delete buttons are red and ask first, and the person always sees whose record is open.
- **Flexibility.** Light and dark mode follow the phone or computer setting; layouts for phone, tablet and computer; text grows with
  the browser's font size; Hindi labels for the new navigation and the Today summary.
- **Craft and delight.** A set of 31 line icons (`static/icons.svg`, used through `<use href>` so the Content-Security-Policy still
  blocks inline code), short, quiet animations (cards rise in, the ring fills, a tick pops), all switched off for people who ask
  their device to reduce motion.
- Checked afterwards, page by page (`dev/page_audit.py` opens all 199 pages a patient, guest and hospital staff can reach and checks
  the HTML; `dev/contrast_check.py` checks every colour pair against WCAG AA). Fixed: a long button and the doctor report table were
  wider than a phone, the hospital header did not fit a phone, narrow table columns, white text on the light dark-mode colours
  (alert counts, red buttons, icon squares; now a `--on-tint` colour), the grey "no range" badge, the focus ring changing a
  button's shape, the tiny "in range" text in the ring, Doctor report missing from the sidebar, and the app icons, favicon and
  install colours still in the old teal.
- New: `templates/more.html`, `static/icons.svg`, an `icon()` template helper and the `/more` page in `app.py`. The style sheet was
  rewritten (`static/css/style.css`); the service worker cache was renamed so installed copies pick up the new look.
- Tests: 121 unit tests, 527 scenario checks and 446 attack checks (the new page is tried automatically) with no findings on SQLite;
  527 scenario and 440 attack checks on MySQL 8.

### Version 5.0: everything left, in one plan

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

### Version 4.2: MediLocker phase 3, health data standards

The app now speaks the languages other health systems understand, using free standards only.

- **LOINC codes for all 48 tests** (`standards.py`), with **UCUM units**: Fasting Blood Glucose is `1558-6` in mg/dL everywhere
  in the world. Every code was checked against the US National Library of Medicine's LOINC search and by its check digit
  (`dev/verify_codes.py`). The codes show next to each test in the hospital's lab view.
- **ICD-10 codes (WHO)** for conditions: pick from 43 common conditions (or type a listed name and the code is filled in), and
  doctors add any ICD-10 code to a visit record. The code is part of the visit's seal. All 43 were checked against WHO's ICD-10
  tabular list.
- **FHIR R4:** *Your data rights → Download your health record as FHIR* gives a file any FHIR system can read: Patient (with
  MediLocker number and ABHA), an Observation per result (LOINC, UCUM, range, low/normal/high), Conditions (ICD-10), allergies,
  medicines, and each hospital visit as an Encounter with a consultation note (Composition), all pointing to the NRCeS profiles for
  ABDM. Hospital staff get **Download for your system (FHIR)** with only the approved sections; it is written to the access log.
- **FHIR import:** *Results → Read the values from a lab report* now also takes a FHIR file (`.json`): values with a known LOINC
  code and the app's unit fill the lab report form for checking; everything else is listed with the reason.
- **ABDM-ready:** an **ABHA address** (`name@abdm`, encrypted like the ABHA number), the hospital's **HFR ID** (admin page, or
  `add_hospital.py ... --hfr IN2910000123`), doctors' **HPR IDs**, and every MediLocker request as an **ABDM-style consent record**
  (purpose code, health information types, expiry) for the patient and the hospital.
- **Not in this phase:** a live ABDM connection. The ABDM sandbox gives an organisation a client ID and secret after it registers
  with the National Health Authority; the steps are in section 13.
- Database: 4 new columns (`users.abha_address`, `conditions.icd10_code`, `visit_records.icd10_code`, `staff.hpr_id`), upgrade
  `sql/08_upgrade_standards.sql`. New files: `standards.py`, `fhir_export.py`, `tests/test_standards.py`; developer tools
  `dev/verify_codes.py`, `dev/validate_fhir.py` (uses the free `fhir.resources` package).
- Tests: 110 unit tests, 440 scenario checks (every FHIR file the tests make is validated), 355 attack checks with no findings,
  on SQLite and MySQL 8.

### Version 4.1: MediLocker phase 2, safe to host

Phase 2 makes the app trustworthy enough to put online later (going online itself is still on hold). Everything uses free tools only.

- **Encryption at rest** (`fieldcrypt.py`): health text in the database is stored encrypted with **AES-256-GCM**: conditions,
  allergies, medicines, notes, lab remarks, hospital visit records, history told in person, request notes, break-glass reasons,
  ABHA numbers and the two-step secrets. The key (`DATA_KEYS` in `config.py`) is never in the database, so a stolen copy of the
  database or a backup can't be read. Reading is automatic: `db.query()` decrypts every value, so pages did not change. A changed
  ciphertext shows as "[unreadable ...]" instead of wrong data. Duplicate allergies are still refused through a keyed fingerprint
  (a *blind index*). `encrypt_data.py` encrypts existing rows and moves everything to a new key. **Lose the key, lose the data:**
  keep a copy of `config.py` (or just the key) somewhere safe and separate.
- **Encrypted backups:** `dev/backup_db.py` runs mysqldump and encrypts the result in memory (never a plain file on disk);
  `dev/restore_db.py` restores into any database and refuses to overwrite the live one without `--overwrite-live`.
- **Two-step sign-in** (`twofactor.py`, RFC 6238 TOTP): after the password, a 6-digit code from any free authenticator app
  (Google Authenticator, Microsoft Authenticator, Aegis, FreeOTP). Each code works once; 10 one-time backup codes; patients can also
  ask for an **emailed code**. **Required for hospital staff** (set up at the first login; admins can reset a lost phone), optional
  for patients (Profile → Two-step sign-in). Break-glass now needs the second person's **password and authenticator code**.
  No SMS: it costs money and needs DLT registration in India.
- **Privacy law (DPDP Act 2023 and Rules 2025):** a plain-language, versioned **privacy notice** (`/privacy`); agreement at
  registration and again when the notice changes, kept in `consent_records`; **Your data rights** (`/rights`): what you agreed to,
  **switch MediLocker off** (hospitals can't find you, waiting requests are cancelled, open access ends), **download everything**
  (JSON), correct or delete, choose a **nominee**, and file a **grievance** (reference number, answered within 90 days; the officer
  answers with `grievances.py`). Hospitals accept **hospital terms** before their staff can use MediLocker. When an account is
  deleted, its access log is kept for one year **without identity**, then `purge_old_logs.py` deletes it.
- **Limits and alerts:** per-address limits on logins, codes, registrations, password resets, grievances and staff logins (only a
  keyed hash of the address is stored); an **email when someone signs in from a new browser**; a **watch list** for hospital admins
  (many different patients in a day, repeated emergency access).
- **Sessions are also kept on the server** (`user_sessions`), so logging out ends the session even if someone copied the cookie.
- **Security test:** `dev/attack_suite.py` tries to break in (every route found automatically: anonymous access, CSRF, other
  people's data, injection, redirects, session tricks, headers, lockouts, two-step bypass, plain text in the database file, secrets
  in the zip): **342 checks, 0 findings** (its first run found the cookie-after-logout weakness, now fixed). `bandit` and `pip-audit`
  found nothing to fix. Everything is written up in **`SECURITY.md`**: threat model, results, honest limits, a checklist for an
  outside tester, and what to do in a data breach (Data Protection Board within 72 hours).
- Database: 7 new tables (27 in all), new columns on `users`, `staff` and `allergies`, wider encrypted columns; upgrade script
  `sql/07_upgrade_safe_hosting.sql`, then `python encrypt_data.py`. New files: `fieldcrypt.py`, `twofactor.py`, `privacy.py`,
  `encrypt_data.py`, `grievances.py`, `purge_old_logs.py`, `SECURITY.md`, 6 templates, 3 test files. New package: `cryptography`.
- Tests: 97 unit tests, 405 scenario checks, 342 attack checks, on SQLite and MySQL 8.

### Version 4.0: MediLocker, phase 1

MediLocker is the goal of the project: a DigiLocker for medical records. A patient shows their **MediLocker number** (or the QR code on
their card) at a hospital; the hospital, signed in with its **Hospital Code**, asks to see the record; **nothing opens until the patient
or a guardian approves**, in the app or with a 6-digit code emailed to them. The plan and its reasons are in `MediLocker_Review.html`.

- **MediLocker page** (`/locker`, new menu item): your 12-digit MediLocker number (the last digit is a **Verhoeff check digit**, the
  scheme Aadhaar uses, so every single mistyped digit and every swap of two neighbouring digits is caught), a QR code, a printable
  wallet card (blood group and allergies only if you tick it), an optional ABHA number for linking to ABDM later, requests waiting for
  your answer (Approve / Refuse), open access with **End access now**, hospital records, guardians, and **who opened your record**:
  "Dr. Arjun Rao viewed the lab results, 6 Dec 2026 10:15".
- **Hospital portal** (`/hospital`, its own dark header): staff log in with Hospital Code + username + password. Roles: ADMIN (adds
  staff, reviews emergencies and the access log), DOCTOR, NURSE, DESK. **Find patient** shows only "R***, Male, 58" before approval.
  A **request** names its purpose, the sections needed (the emergency summary always; lab results, conditions and medicines history,
  lifestyle, hospital records only if ticked) and a duration (2 hours, 24 hours, 7 days). Unanswered requests expire after 15 minutes;
  5 wrong codes block a request.
- **Scoped, logged view:** doctors and nurses see only the approved sections until the access ends or the patient ends it; desk
  staff can ask but never see. **Every look is written to an append-only access log** the patient reads.
- **History told in person:** staff write down what the patient or a guardian says, with **who said it, their relationship and when**;
  a doctor can mark it verified. **Visit records** (diagnosis, treatment, notes, follow-up) go into the patient's locker **sealed with
  an HMAC**: if anyone edits one in the database later, the locker shows "Changed after signing!".
- **Guardians:** adults invite another user by their MediLocker number (son, daughter, spouse, carer...); after accepting, the guardian
  can answer hospital requests for them, is shown as an emergency contact, and sees who opened the record (not the results).
- **Break-glass:** a doctor can open the **emergency summary only, for 4 hours**, without approval, after writing a reason and a
  **second staff member confirms with their own password**. The patient and guardians get a banner and an email; the hospital admin
  reviews every use.
- **Protections:** staff lockout after 5 wrong passwords, 30-minute idle logout for staff, number-guessing throttle (10 numbers not
  found in 10 minutes pause lookups for 15 minutes), at most 30 requests per staff member per hour, another hospital can never see a
  request or record, staff and patient sessions never mix, a temporary staff password must be changed at the first login.
- **Operator command:** `python add_hospital.py "City Care Hospital" Bengaluru admin_username "Admin Name"` creates a hospital, its
  code and a first admin (standing in for the national facility registry, HFR).
- **Demo:** `seed_demo.py` now also creates *City Care Hospital (demo)*, Hospital Code `DEMOCITY`, staff `demo_admin`, `demo_doctor`,
  `demo_nurse`, `demo_desk` (password `Demo1234`), makes Asha her father Ravi's guardian, and gives Ravi a past signed visit.
- **Not in this phase:** children's lockers (with family profiles later), real ABHA checks and ABDM, SMS codes, FHIR export,
  government dashboards, hospital self-signup, going online.
- Database: 8 new tables (20 in all), 2 new columns on `users`, upgrade script `sql/06_upgrade_medilocker.sql`. New files:
  `locker_logic.py`, `medilocker.py`, `add_hospital.py`, `templates/locker/`, `templates/hospital/`, `tests/test_locker_logic.py`.
  New package: `segno` (QR codes, pure Python).
- Tests: 74 unit tests, 298 scenario checks (67 of them for MediLocker), on SQLite and MySQL 8.

### Version 3.2: ready to go online, installable, email reminders

Change 8 of the healthcare needs review.

- **Ready for a real server:** `wsgi.py` and a `Procfile` run the app with **waitress** (a production web server that works on
  Windows and Linux) instead of Flask's development server. With `BEHIND_PROXY=1` the app trusts the host's HTTPS proxy; with
  `SECURE_COOKIES=1` it also sends **HSTS** (always use https). **`/healthz`** answers "ok" when the app and database work, for the
  host's health check. Section 4.6 explains putting it online in general, and 4.7 step by step on DigitalOcean (Bangalore), the recommended host:
  `.do/app.yaml` describes the whole app, `.python-version` pins Python 3.14, and `config_env.py` lets the server run from
  environment variables alone (your `config.py` is never uploaded; without a real `SECRET_KEY` the app refuses to start).
- **Install it like an app:** a web app manifest, icons (`static/icons`, drawn by `dev/make_icons.py`) and a **service worker**
  (`/sw.js`). On a phone, "Add to Home screen" gives a full-screen app with its own icon. Without a connection it shows an
  "You are offline" page. **Privacy:** the service worker only stores the app's own CSS, JavaScript, icons and the offline page,
  never a page with health data.
- **Email reminders:** in Profile → *Email and reminders*, add an email and tick *Email me reminders*. The address must be
  **confirmed** with an emailed link (valid 3 days; a new link at most every 5 minutes) before anything is sent to it.
  `send_reminders.py`, run once a day, emails each person **at most once a week**, only when a check-up is overdue or due within two
  months or a medicine course ends within a week. **The email only gives numbers** ("2 check-ups are overdue"), never the names of
  tests, results or medicines, because email is not a private place. Every email ends with a **stop link** that works without
  logging in (it asks first, so a mail scanner opening the link changes nothing).
- **No mail server yet?** Leave `SMTP_HOST` empty and every email is written into the `outbox` folder as a `.eml` file instead
  (open it with any mail program). `send_reminders.py --dry-run` does the same even when a mail server is set up.
- New settings in `config.py`: `APP_URL`, `BEHIND_PROXY`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`
  (all can come from environment variables; an older `config.py` without them still works).
- Database: 5 new columns on `users`, upgrade script `sql/05_upgrade_v3_2.sql`.
- New files: `mailer.py`, `reminders.py`, `send_reminders.py`, `wsgi.py`, `Procfile`, `static/js/sw.js`, `static/icons/*.png`,
  `templates/notice.html`, `templates/offline.html`, `tests/test_reminders.py`. New package: `waitress`.
- Tests: 60 unit tests, 229 scenario checks (including the whole email flow, written to a temporary outbox).

### Version 3.1: read a lab report PDF

Change 7 of the healthcare needs review.

- **Read a lab report** (`/health/import`; links on the lab report page, the Results page and the dashboard): upload the PDF your lab
  sent, or paste the text from its website. The app reads every line, recognises the 48 tests under the names labs commonly print
  (*SGPT*, *TLC*, *Glucose - Fasting*, *25-OH Vitamin D*, *TSH 3rd Generation*...), takes the value after the name and the unit after the value,
  and opens the **lab report form already filled in**. Nothing is saved until you check the values and press Save, so every existing check
  (impossible values, likely unit mistakes, replacing a saved value) still applies.
- **Units are converted** when the report uses another one, and the note on that row says so (it is kept as the result's remark):
  glucose, cholesterol and triglycerides in mmol/L, HbA1c in mmol/mol, hemoglobin and albumin in g/L, creatinine, uric acid and bilirubin
  in µmol/L, vitamin D, folate and B12 in nmol/L or pmol/L, platelets in lakhs, white cells in thousands, CRP in mg/dL; **urea becomes BUN**.
- The **sample collection date** becomes the report date (never the date of birth printed on the report).
- Lines that are not the plain result are skipped: ratios (Chol/HDL, A/G), estimated average glucose, VLDL and non-HDL, direct bilirubin,
  MCH/MCHC, urine values, post-meal and random glucose, method notes.
- "What was read, line by line" shows each value next to the line of the report it came from.
- The file is read in memory and **never stored**. Uploads are limited to 6 MB and 20 pages on this one page; every other form keeps
  the 256 KB limit. Scanned PDFs and photos have no text to read, and the page says so (reading those needs OCR: later).
- New file `report_reader.py` (no Flask, no database) and `tests/test_report_reader.py` (14 tests); one new package, `pypdf`.
- `dev/make_sample_report.py` writes `dev/sample_lab_report.pdf`, a made-up Indian-style report to try it with.
- Tests: 52 unit tests, 193 scenario checks.

### Version 3: the healthcare needs agenda

Version 3 adds the five changes ranked 2 to 6 in the healthcare needs review (`Healthcare_Needs_Tally.html` next to this guide).
Change 1 of that list, several readings a day, is left for later.

- **My record** (`/record`, new menu item): **allergies** (with severity), **conditions** (active or resolved, with a diagnosis date) and
  **medicines and supplements** (dose, how often, what for, from and until). "Stopped today" keeps a medicine in your history; a dose change is
  a stop plus a new entry, so the History page can show "Atorvastatin 10 mg started 5 Feb 2026" next to your LDL results.
  Blood group and smoking status are new fields in **Profile**. Everything appears on the **Doctor report** and in a new CSV download.
- **Check-ups** (`/checkups`, new menu item): a personal plan of what is due, built from your age, sex, BMI, smoking, conditions and latest
  results. Lab checks (blood pressure, diabetes screening, cholesterol, kidneys) update themselves when you add results; other checks
  (eye, dental, cervical, breast and bowel screening, lung CT, bone density, tetanus and flu vaccines) are **marked as done**, optionally with
  the next date your doctor gave. Any other result outside its range gets a **"Repeat ..." reminder** 3 months later. Each item is
  Overdue, No record, Due soon (within 2 months) or Up to date, and the dashboard lists the next five.
- **Borderline bands:** a HIGH result of fasting glucose, HbA1c, systolic blood pressure, total and LDL cholesterol or triglycerides now
  says which band it is in ("In the prediabetes range (100–125)", "Borderline high (200–239)"). Borderline results show a yellow
  **Borderline** badge, always get a MEDIUM alert, and change the check-up plan (prediabetes: yearly; diabetes range: confirm within a month).
- **Heart and stroke risk:** the Framingham 10-year general cardiovascular risk score (D'Agostino 2008) from age, sex, total and HDL
  cholesterol, systolic blood pressure, blood pressure medicine, smoking and diabetes, with every value used shown. It explains itself
  when it cannot be worked out (gender Other, age outside 30–74, an existing heart condition, missing results).
- **13 new tests** (48 in total) in three new categories: **Kidney** (creatinine, eGFR, BUN, urine albumin-creatinine ratio, uric acid),
  **Liver** (ALT, AST, total bilirubin, albumin, alkaline phosphatase) and **Thyroid** (TSH, Free T4), plus **CRP**. Each has reference
  ranges, guidance and a unit-conversion tip. History for creatinine also shows the **estimated GFR** (CKD-EPI 2021 equation).
- **Weight history, waist, smoking and alcohol** in the daily log. Weight has a personal healthy range from your height (BMI 18.5–24.9);
  waist uses the IDF South Asian cut-offs (men under 90 cm, women under 80 cm); alcohol counts standard drinks. Logging your newest
  weight updates your profile weight and BMI, and changing the weight in Profile adds it to the history. The extra columns only appear
  once you have logged them.
- **Database:** 4 new tables (`conditions`, `allergies`, `medications`, `checkups_done`), 2 new columns on `users`, 4 on
  `lifestyle_records`. Existing databases are upgraded with `sql/04_upgrade_v3.sql` (nothing is deleted).
- **Tests:** 38 unit tests (was 21), including the published Framingham worked example (woman, 61: 10.5%) and CKD-EPI values;
  170 scenario checks in `dev/e2e.py` (was 109), passing on SQLite and on MySQL 8.

### Version 2.1

- **Full lab report form** (`/health/lab-report`, button **+ Add a full lab report**): all 35 tests on one page, grouped by category, with one report date and an optional lab name. Type only the values on your report; empty boxes are skipped.
  - Each row shows your reference range and your last result, and live-checks the value as you type (Low / In range / High, "Use a dot", "⚠" for a likely unit mistake).
  - A search box ("chol", "vitamin") and an "Only tests I have had before" switch shorten the list. **Enter** jumps to the next box instead of sending a half-typed report.
  - **All or nothing:** if any value is wrong, nothing is saved and every typed value stays on the page, with the problem rows in red. Rows that look like a unit mistake, or that replace a value already saved for that date, are shown in yellow and need **Save anyway**, which only confirms exactly those values.
  - The whole report is saved in **one transaction**, then you see a summary ("5 new results saved. 3 in range, 2 high. 1 alert opened") and the Results page filtered to that date.
  - **Edit a saved report:** pick a date from "Edit a saved report" and all values from that date are filled in. Unchanged values are not saved again.
  - The browser warns before you leave the page with values you have not saved.
- **Forgot password in two steps:** first username + recovery code, then the new password. A typo in the new password no longer means typing the code again. The code is used up only when the new password is set; the verified step expires after 10 minutes, and stops working if the code was changed in the meantime.
- **Recovery code page:** shows the username, can download the code as a `.txt` file, and the Continue button waits for "I have saved this code".
- **`reset_password.py`** for the person who runs the app: resets a password for a user who lost their recovery code, unlocks the account, logs it out everywhere and prints a new recovery code. The login page error now links to the reset page.
- **Edge cases fixed:**
  - `5,4` was silently read as **54** (commas were removed as thousands separators). Now only real thousands groups such as `7,200` are accepted; `5,4` is refused with "use a dot for decimals". `1e3`, `+5` and non-ASCII digits are refused too.
  - Logged out automatically after **60 minutes without activity** (health data on a shared computer).
  - Deleting a lifestyle day or resolving an alert now returns to the same page and filters, instead of the first page (and no longer shows "There is no entry for that date" after deleting the day you were editing).
- **Results page:** filter by date (click a date in the table), "Edit this report" for that date.
- **Design:** softer background, frosted top bar, accent stripe on the summary cards, striped tables, a lab-report call-out on the Results page, step indicator on the reset page, sticky save bar on the lab report.

### Bugs fixed from version 1

| Problem in version 1 | What happens now |
|---|---|
| Deleting your newest result left the previous result as the latest without an alert, even if it was LOW/HIGH (its alert had been closed earlier). | Deleting the newest result re-checks that test: the previous result becomes current and its alert opens again. |
| `alert_text` mixed Decimal and float (`value - bound`), which crashes with `TypeError` if a MySQL column is FLOAT. | Every number goes through `to_dec()` first. |
| A one-sided range was shown as "4 to —" or "0 to 199.9". | Shown as "≥ 4" and "≤ 199.9". |
| Users with gender OTHER got "NO RANGE" for 7 tests that have only male/female ranges (hemoglobin, RBC, hematocrit, ferritin, iron, HDL). | They get the combined range (lowest minimum to highest maximum), marked with *. |
| A database error showed a raw `<h1>Database error</h1>` page with the error text unescaped, or a crash if the connection failed before the `try`. | One friendly error page for database problems, 404, 400 and 500. Details only while `DEBUG` is on. |
| Lifestyle "saved" vs "updated" message was wrong when the values did not change (`rowcount` is 0). | The app checks for an existing day first. |
| Logging the same day twice wiped the values you left empty. | "Log a day" now fills in only the boxes you typed; Edit replaces the whole day. |
| Height 50 cm with weight 300 kg was accepted (BMI 1200). | Height and weight must make a believable BMI (10 to 90). |
| `activity_level` accepted any text from a tampered form. | Only the four levels are accepted (and a CHECK in the new schema). |
| Logout was a link (GET), so any site could log you out with an image tag. | Logout is a POST form with a CSRF token. |
| The Back button after logout showed cached health pages. | Pages are sent with `Cache-Control: no-store`. |
| Every result made one extra query to find its range (N+1 queries). | All 41 ranges are loaded once per request. |
| The `CREATE TABLE` statements for 6 of the 8 tables were missing, so the database could not be rebuilt on another computer. | `sql/01_schema.sql` creates everything from nothing. |

### New features

- **Security:** CSRF tokens on every form, account lock after 5 wrong passwords (15 minutes), same response time for unknown usernames, a fresh session on login, other devices logged out when the password changes, security headers (Content-Security-Policy, no framing), safe `next=` redirects.
- **Forgot password** with a one-time **recovery code** (no email needed). Shown once at sign-up, stored only as a hash, replaced after each use.
- **Profile page:** edit details, change password, create a new recovery code, download your data, delete your account. Changing gender or date of birth re-checks every result and alert.
- **Edit a result** (value, date, remarks), with a check that the new date is free.
- **Safety checks on values:** impossible values are refused with a hint (98.6 in °C, HbA1c 48), and values far outside the range (likely a wrong unit, such as platelets 250 instead of 250,000) ask "Save anyway?". Replacing a same-day result also asks first.
- **Live hints (JavaScript):** unit, your reference range and "this value would be: High" while you type; password strength; inline form errors; delete confirmations.
- **Charts** on History (inline SVG, no library, works offline), with the reference range or lifestyle target shaded.
- **Doctor report:** a printable one-page summary. **CSV downloads** of results and lifestyle.
- **Dashboard:** results grouped by category, a status meter, lifestyle progress bars, a note for results over a year old, a getting-started panel for new users.
- **Filters and pages** on Results and Alerts; Open / Resolved / All tabs and "Resolve all" on Alerts.
- **Design:** new stylesheet with light and dark mode, mobile layout, print layout, keyboard focus styles and screen-reader labels.
- **Demo data:** `seed_demo.py` creates two fictional users with a year of results.
- **Tests:** `tests/test_logic.py` (21 tests, no database needed).

---

## 2. What the app does

| Page | What you can do |
|---|---|
| Register / Log in | Adults only (18+). Passwords hashed. Recovery code shown once. |
| Forgot password | Step 1: username + recovery code. Step 2: new password (within 10 minutes). |
| Dashboard | Summary cards, needs attention, lifestyle this week, check-ups coming up, latest result per test grouped by category. |
| Lab report | Type a whole lab report (many tests, one date) at once; re-open a saved date to edit it. |
| Read a lab report | Upload a lab report PDF or paste its text; the lab report form opens filled in, for checking before saving. |
| Results | Add a single result with live hints; filter by test, status or date; edit; delete. One result per test per day. |
| History | Chart and table for one test or one lifestyle measure, with change since the previous entry. |
| Lifestyle | Sleep, exercise, water, steps, and optionally weight, waist, cigarettes and alcohol per day; 7-day and 30-day averages against targets (weight, waist and alcohol targets are personal); edit and delete. |
| My record | Allergies, conditions, medicines and supplements; mark a medicine stopped. |
| Check-ups | Heart and stroke risk; a personal check-up plan with due dates; mark screenings and vaccines as done. |
| Guidance | Food, lifestyle and doctor advice for your latest LOW/HIGH results. |
| Alerts | Open, resolved and all alerts; resolve one or all. |
| Profile | Details (including smoking status and blood group), password, recovery code, email and weekly reminders, data download, delete account. |
| MediLocker | Your locker number, QR code and printable card; approve or refuse hospital requests; end access; guardians; hospital records; who opened your record. |
| Hospital portal | Staff (Hospital Code + username): find a patient, request access, enter the patient's code, see the approved sections, write down reported history, add signed visit records, emergency access, staff accounts, reviews and access log. |
| Install | On a phone or computer, "Add to Home screen" / "Install app" (needs https). Offline, it shows a "You are offline" page. |

Status rules: the app picks the range for the test, your gender and **your age on the test date**. For six tests a HIGH result also gets a band (borderline or high). Limits count as in range (70 is in range for 70–99). Status is calculated when a page is shown, never stored, so correcting a range fixes every old result at once.

Alert rules: only the newest result of a test can have an open alert. A newer in-range result closes it; a newer out-of-range result replaces it; deleting the newest result brings back the previous one's alert; older (back-dated) results never change alerts. A manually resolved alert stays resolved until that test's newest result changes.

---

## 3. Folder structure

```
HealthPortfolio/
├── app.py                   routes and SQL
├── logic.py                 calculations and checks (no Flask, no database)
├── report_reader.py         reads test values out of a lab report's text or PDF
├── db.py                    one database connection per request
├── config.py                passwords and settings (never upload it)
├── seed_demo.py             creates two demo users
├── reset_password.py        admin: reset a password for someone without a recovery code
├── mailer.py                sends email, or writes it to outbox/ when no mail server is set up
├── reminders.py             what a reminder says and when it is sent (no database)
├── send_reminders.py        run once a day: sends the weekly reminders
├── locker_logic.py          MediLocker rules: numbers and check digits, codes, request states, seals (no database)
├── medilocker.py            MediLocker pages: /locker for patients, /hospital for hospital staff
├── add_hospital.py          operator: add a hospital, its Hospital Code and first admin
├── fieldcrypt.py            encryption at rest: AES-256-GCM for health text, blind index (no database)
├── twofactor.py             two-step sign-in: authenticator codes (TOTP) and backup codes (no database)
├── privacy.py               DPDP Act rules: notice version, purposes, retention, grievances (no database)
├── encrypt_data.py          operator: encrypt existing rows, change keys, check (--check)
├── grievances.py            grievance officer: list and answer grievances
├── purge_old_logs.py        run once a day: deletes records past their keeping period
├── SECURITY.md              threat model, test results, limits, tester checklist, breach runbook
├── standards.py             LOINC + UCUM per test, WHO ICD-10 list, ABDM codes and IDs (no database)
├── fhir_export.py           FHIR R4: builds a Bundle from the record; reads lab values from one (no database)
├── family.py                family profiles, children's lockers, handover at 18 (/family, /claim)
├── documents.py             the document vault: files stored encrypted (/documents)
├── sharing.py               read-only links for a doctor or carer (/share, /s/<link>)
├── health_import.py         reads Apple Health exports and CSV files (no database)
├── phone_import.py          phone import page, medicine chart, today's doses
├── public_stats.py          operator: anonymised statistics (small numbers hidden)
├── i18n.py                  English and Hindi text for the patient pages
├── pilot/                   the pilot kit: checklist, onboarding, staff guide, consent script, evaluation plan
├── wsgi.py  Procfile        start the app on a real server with waitress
├── config_env.py            settings from environment variables only (used on a host, where there is no config.py)
├── .do/app.yaml             DigitalOcean App Platform spec: web service, daily reminder job, database
├── .python-version          the Python version for the host (3.14)
├── requirements.txt
├── .gitignore
├── sql/
│   ├── 01_schema.sql            all 32 tables (new computer)
│   ├── 02_reference_data.sql    tests, ranges, guidance (safe to re-run)
│   ├── 03_upgrade_existing.sql  version 1 → 2: adds the login columns
│   ├── 04_upgrade_v3.sql        version 2 → 3: record, check-ups and new log columns
│   ├── 05_upgrade_v3_2.sql      version 3 / 3.1 → 3.2: email and reminder columns
│   ├── 06_upgrade_medilocker.sql version 3.2 → 4: MediLocker
│   ├── 07_upgrade_safe_hosting.sql version 4.0 → 4.1: encryption, two-step sign-in, consent
│   ├── 08_upgrade_standards.sql version 4.1 → 4.2: ICD-10, ABHA address, HPR ID
│   └── 09_upgrade_v5.sql        version 4.2 → 5.0: family, private records, sharing, documents, doses
├── templates/
│   ├── base.html  _macros.html  _result_form_fields.html
│   ├── login.html  register.html  forgot_password.html  recovery_code.html
│   ├── dashboard.html  more.html  health_data.html  health_edit.html  lab_report.html  import_report.html  history.html
│   ├── lifestyle.html  record.html  checkups.html  guidance.html  alerts.html  profile.html
│   ├── error.html  notice.html  offline.html
│   ├── login_code.html  two_step.html  privacy.html  notice_update.html  rights.html   (version 4.1)
│   ├── family.html  claim.html  documents.html  share.html  share_pin.html  share_view.html
│   ├── phone_import.html  medicine_chart.html  leaflet.html  privacy_hi.html      (version 5.0)
│   ├── locker/     locker.html  card.html                       (patients)
│   └── hospital/   hospital_base.html  login.html  password.html  home.html  find.html
│                   request.html  patient.html  emergency.html  staff.html  reviews.html  terms.html  pilot.html   (hospital staff)
├── static/
│   ├── css/style.css
│   ├── js/app.js  js/sw.js (service worker)
│   ├── icons/ (app icons)
│   ├── icons.svg (the line icons, design 6.0)
│   └── favicon.svg
└── tests/
    ├── test_logic.py
    ├── test_report_reader.py
    ├── test_reminders.py
    ├── test_locker_logic.py
    ├── test_fieldcrypt.py
    ├── test_twofactor.py
    ├── test_privacy.py
    ├── test_standards.py
    └── test_v5.py
```

`templates` and `static` must be spelled exactly like that, in lowercase. Files starting with `_` are pieces that other templates include; they are never opened as pages.

---

## 4. Setup

### 4.1 Install

Open the `HealthPortfolio` folder in VS Code, then in its terminal (this installs Flask, the MySQL connector, `pypdf` for lab report PDFs, `segno` for QR codes, `waitress` and `cryptography` for encryption):

```
pip install -r requirements.txt
```

### 4.2 Settings

Open `config.py` and put in your real MySQL password and a long random secret key. To generate a key:

```
python -c "import secrets; print(secrets.token_hex(32))"
```

Version 4.1 also needs a **data key** for encryption at rest. Make one and paste it between the quotes of `DATA_KEYS`:

```
python encrypt_data.py --new-key
```

**Keep a copy of this key** apart from the computer (a password manager, or a USB stick in a drawer). Without it the encrypted health
text can never be read again, not even by you. Also set `GRIEVANCE_NAME` and `GRIEVANCE_EMAIL`: they are shown on the privacy notice.

### 4.3 Database: choose ONE of these

**A00000. You have the database from version 4.2.** Make an encrypted backup and run `09_upgrade_v5.sql` once:

```
python ../dev/backup_db.py --name before_v5
mysql -u root -p < sql/09_upgrade_v5.sql
```

Everyone sees the privacy notice (version 2) once at their next login.

**A0000. You have the database from version 4.1.** Make an encrypted backup and run `08_upgrade_standards.sql` once:

```
python ../dev/backup_db.py --name before_standards
mysql -u root -p < sql/08_upgrade_standards.sql
```

Then A00000.

**A000. You have the database from version 4.0.** Make an encrypted backup, run `07_upgrade_safe_hosting.sql` once, then encrypt
the text that is already there (from the `HealthPortfolio` folder):

```
python ../dev/backup_db.py --name before_safe_hosting
mysql -u root -p < sql/07_upgrade_safe_hosting.sql
python encrypt_data.py
python encrypt_data.py --check
```

The last command should say "All sensitive text is encrypted". Everyone sees the new privacy notice once at their next login. Then A0000.

**A00. You have the database from version 3.2.** Run `06_upgrade_medilocker.sql` once (it adds MediLocker; locker numbers are given
out at each person's next login), then A000:

```
mysql -u root -p < sql/06_upgrade_medilocker.sql
```

**A0. You have the database from version 3 or 3.1.** Run `05_upgrade_v3_2.sql` once (it adds the email columns), then A00:

```
mysql -u root -p < sql/05_upgrade_v3_2.sql
```

**A. You already have the `healthcare` database from version 2.** Run the version 3 upgrade once, then refresh the reference data
(this adds the 13 new tests), then the version 3.2 upgrade (A0). None of them deletes anything of yours:

```
mysql -u root -p < sql/04_upgrade_v3.sql
mysql -u root -p --default-character-set=utf8mb4 < sql/02_reference_data.sql
```

**A1. You have the database from version 1.** Run `03_upgrade_existing.sql` first, then the two commands of A:

```
mysql -u root -p < sql/03_upgrade_existing.sql
```

Then refresh tests, ranges and guidance:

```
mysql -u root -p --default-character-set=utf8mb4 < sql/02_reference_data.sql
```

Your existing accounts have no recovery code yet: log in, open **Profile**, press **Create a recovery code**.

**B. New computer or empty MySQL.** Create everything:

```
mysql -u root -p < sql/01_schema.sql
mysql -u root -p --default-character-set=utf8mb4 < sql/02_reference_data.sql
```

In PowerShell, `<` does not work. Use `cmd /c "mysql -u root -p < sql\01_schema.sql"`, or open the file in MySQL Workbench and run it there.

### 4.4 Demo data (optional)

```
python seed_demo.py
```

This creates `demo_asha` and `demo_ravi`, both with password `Demo1234`, and prints their recovery codes. Hospital staff of the demo hospital sign in with a code too: add the printed demo secret to an authenticator app, or run `python ../dev/demo_code.py` to see the current code. Asha's results are mostly in range; Ravi has high cholesterol, glucose and blood pressure, so he shows alerts, guidance and charts. Both also get allergies, conditions, medicines, check-ups and a weekly weight; Ravi's statin start shows on his LDL history and his heart risk is high. Running it again recreates only those two accounts.

### 4.5 Run

Run from the **terminal**, not VS Code's debugger or play button:

```
python app.py
```

Open `http://127.0.0.1:5000`. Stop with `Ctrl+C`. Flask restarts itself when you save a file while `DEBUG` is on.

### 4.6 Put it online

The app is ready for a real server; what it needs from you are two accounts: one for the app and one for the MySQL database.

**1. Choose where it runs.** Any host that runs a Python web app works (for example Render, Railway or PythonAnywhere), with a
managed MySQL 8 database (from the same company, or a database host such as Aiven). Put both in the **same region**; for people in
India choose a Mumbai region if it is offered (faster, and the simplest position for Indian health-data rules; check the current DPDP rules).

**2. Create the database** on the MySQL host and run `sql/01_schema.sql` and `sql/02_reference_data.sql` against it, as in 4.3
(the scripts create the database called `healthcare`; if your host gives you a database with another name, change the
`CREATE DATABASE` and `USE` lines). To take your own data along instead, export it with
`mysqldump -u root -p --databases healthcare > healthcare.sql` and import that file.

**3. Set these environment variables** on the app host (never put real values in the code):

| Variable | Value |
|---|---|
| `FLASK_DEBUG` | `0` |
| `SECRET_KEY` | a new long random string: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `SECURE_COOKIES` | `1` (the site is https) |
| `BEHIND_PROXY` | `1` (the host puts https in front of the app) |
| `APP_URL` | the address people open, e.g. `https://health.example.org` (used in email links) |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | from the MySQL host |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | from your email provider (step 6); leave out to keep emails in `outbox/` |
| `DATA_KEYS` | `k1:` followed by the data key from your `config.py` (the SAME key, or the moved data can't be read) |
| `GRIEVANCE_EMAIL`, `GRIEVANCE_NAME` | where grievances go, and the name shown on the privacy notice |

**4. Start command:** `waitress-serve --listen=0.0.0.0:$PORT wsgi:app` (this is the `Procfile`; most hosts read it by themselves).
Build command: `pip install -r requirements.txt`. Health check path: `/healthz`.

**5. Daily reminders:** add a scheduled job (often called a *cron job*) on the host that runs `python send_reminders.py` once a day,
for example `0 9 * * *` (09:00 every day). It decides by itself who gets an email, at most once a week each.
On your own Windows computer the same can be done with Task Scheduler, in a terminal:

```
schtasks /Create /SC DAILY /ST 09:00 /TN "Health Portfolio reminders" /TR "python \"C:\path\to\HealthPortfolio\send_reminders.py\""
```

**6. Email:** any SMTP provider works (a transactional email service, or your own mailbox with an app password for small use).
Put its server, port (587, or 465 for SSL), user name, password and sender address in the `SMTP_` variables. First try
`python send_reminders.py --dry-run`: it writes the emails into `outbox/` without sending them.

**7. Before you share the address:** open `/healthz` (should say `ok`), log in, check the padlock in the address bar, and turn on the
database host's automatic backups. The app does not have a privacy notice or consent screen yet (see the MediLocker review): add
one before strangers use it.

**8. Install on a phone:** open the address in Chrome on Android and choose *Install app* (or *Add to Home screen*); on an iPhone
use Safari → Share → *Add to Home Screen*. Installing needs https, so it works on the online address, not on `127.0.0.1` from a phone.

### 4.7 Step by step on DigitalOcean (recommended)

**Why this host:** DigitalOcean's App Platform runs in **Bangalore** (`blr`) and its managed MySQL runs there too, so the health data
stays in India; it builds Python apps straight from GitHub, gives https automatically, runs the daily reminder job as a
**scheduled job** (billed only while it runs), and the managed database is backed up by DigitalOcean. Cost at December 2026 prices:
about **$5/month** for the web service plus **from $15/month** for the database. (A free demo, for fictional data only, is in 4.8.)

**1. Put the app on GitHub (private).** Upload **only the `HealthPortfolio` folder**, never the folder above it: `dev/backups` there
holds real health data. `config.py` (your passwords) and `outbox/` stay out because of `.gitignore`. With Git installed, in a terminal:

```
cd HealthPortfolio
git init -b main
git add .
git status
```

Check that `config.py` is **not** in the list, then:

```
git commit -m "Health Portfolio 3.2"
git remote add origin https://github.com/YOUR-GITHUB-NAME/health-portfolio.git
git push -u origin main
```

(Create the empty private repository `health-portfolio` on github.com first.)

**2. Create the database.** In DigitalOcean: *Create → Databases → MySQL 8*, datacenter **Bangalore (BLR1)**, the smallest size,
name `health-portfolio-db`. When it is ready, open it and add a database called `healthcare` (*Users & Databases*).

**3. Create the tables.** On the database's *Overview* page, add your computer under *Trusted sources* for now and copy the host,
port (usually 25060), user `doadmin` and password. Then, in the `HealthPortfolio` folder (PowerShell):

```
cmd /c "mysql -h YOUR-DB-HOST -P 25060 -u doadmin -p --ssl-mode=REQUIRED --default-character-set=utf8mb4 < sql\01_schema.sql"
cmd /c "mysql -h YOUR-DB-HOST -P 25060 -u doadmin -p --ssl-mode=REQUIRED --default-character-set=utf8mb4 < sql\02_reference_data.sql"
```

(Use the full path to `mysql.exe` if `mysql` is not found, as in the README.) To take your own data along instead, import a
`mysqldump` of your local database the same way.

**4. Create the app from the spec.** Open `.do/app.yaml`, replace `YOUR-GITHUB-NAME` (three places), commit and push. Then either
install DigitalOcean's `doctl` tool and run `doctl apps create --spec .do/app.yaml`, or in the control panel choose
*Create → App Platform*, connect GitHub, pick the repository, and paste the spec into the app's *App Spec* editor. The spec creates
the web service, the `reminders` job (every day at 09:00 India time), the `purge-old-logs` job (03:30) and attaches the database.

**5. Add the secret keys.** In the app: *Settings → App-Level Environment Variables*, add `SECRET_KEY` with the output of
`python -c "import secrets; print(secrets.token_hex(32))"`, `DATA_KEYS` as `k1:` + your data key, and `GRIEVANCE_EMAIL`; tick
**Encrypt** for the first two, save. The app redeploys. Without this key, or with
a short or placeholder one, the app stops at start-up with a message saying so (that is on purpose).

**6. Check it.** Open `https://YOUR-APP.ondigitalocean.app/healthz`: it should say `ok`. Then open the address, register your own
account and add a result. In *Runtime Logs* you can see the server's output.

**7. Close the database to the internet.** Back on the database's *Trusted sources*, remove your computer and keep only the app.

**8. Email (when you are ready).** Add `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` (encrypted) and `MAIL_FROM` as
app-level variables. Until then the job writes nothing anyone can read, because a server's `outbox` folder is thrown away on every deploy:
set up email before switching reminders on for real users. The job's logs show each run ("Done: sent 2, nothing due 5").

**9. Your own address (optional).** *Settings → Domains* adds a domain such as `health.example.org`; https is set up for it automatically.

### 4.8 Free online demo: PythonAnywhere

This is how the public demo at **https://yaswanthreddysanivarapu.pythonanywhere.com** was set up (7 Dec 2026). It is free, but it is a
**demo for fictional data only**: PythonAnywhere's servers are not in India, the demo passwords are public, and every page says so in
a banner. Real patients need the MySQL setup in 4.1–4.7.

PythonAnywhere's free (Beginner) plan has one web app at `USERNAME.pythonanywhere.com`, 512 MB of disk and Python 3.13, but **no MySQL
for accounts made after 15 January 2026**. So the demo runs on SQLite through `sqlite_demo.py`, the same stand-in the scenario tests
use (all 527 pass on it, on Python 3.13 too).

1. Sign up for the free **Beginner** account (pricing page, below the paid plans) and sign in.
2. **Files** tab → *Upload a file* → `Health_Portfolio_App.zip`.
3. **Consoles** tab → *Bash*, then:
   ```bash
   cd ~ && unzip -q Health_Portfolio_App.zip && cd Health_Portfolio_App/HealthPortfolio
   pip3.13 install --user -r requirements.txt
   python3.13 pythonanywhere_setup.py
   ```
   `pythonanywhere_setup.py` writes `config.py` for the demo (debugging off, https cookies, `DEMO_SITE = True`, and a **new** secret
   key and data key made on the server), creates the demo database `~/healthportfolio_data/demo.db` with the demo patients and hospital,
   and writes the web app's WSGI file. It refuses to run anywhere but PythonAnywhere and never overwrites a `config.py` with real
   settings; running it again keeps the keys and the database.
4. **Web** tab → *Add a new web app* → Next → *Manual configuration* → *Python 3.13* → Next. This writes a "Hello World" WSGI file, so
   **run `python3.13 pythonanywhere_setup.py` once more** to put the app's WSGI file back.
5. On the same page: *Static files* → URL `/static/`, directory `/home/USERNAME/Health_Portfolio_App/HealthPortfolio/static`;
   *Force HTTPS* → Enabled; then press the green **Reload** button.
6. **Every month:** sign in, open the Web tab and press **Run until 1 month from today**, or the site is switched off
   (PythonAnywhere emails a week before).

Demo logins: `demo_ravi` / `Demo1234` and `demo_asha` / `Demo1234`; hospital staff at `/hospital/login` with Hospital Code `DEMOCITY`,
`demo_doctor` / `Demo1234`, and the demo authenticator key `DEMOCITYDEMOCITYDEMOCITYDEMOCITY`. To reset the demo, delete
`~/healthportfolio_data/demo.db`, run the setup script again and press Reload. Emails are not sent (no SMTP settings): they go to the
`outbox` folder on the server.

---

## 5. Database

Database name: `healthcare`. Command-line login: `mysql -u root -p`, then `USE healthcare;`.

### 5.1 Tables (32)

| Table | Purpose | Important rules |
|---|---|---|
| `users` | accounts and profile | unique username; gender MALE/FEMALE/OTHER; lock and recovery columns |
| `test_categories` | Vitals, Blood Tests, Vitamins, Minerals, Lipids, Kidney, Liver, Thyroid | |
| `test_types` | the 48 tests and their units | ids are fixed (ranges use them) |
| `reference_ranges` | min/max per test, gender (ALL/MALE/FEMALE) and age | NULL min or max = one-sided |
| `health_records` | a user's test results | `UNIQUE (user_id, test_id, test_date)` |
| `health_alerts` | alerts for LOW/HIGH results | `record_id` deletes with its result (`ON DELETE CASCADE`) |
| `lifestyle_records` | sleep, exercise, water, steps, weight, waist, cigarettes, alcohol per day | `UNIQUE (user_id, record_date)` |
| `guidance` | advice per test and LOW/HIGH | `UNIQUE (test_id, status)` |
| `conditions` | a user's diagnosed conditions | `is_active` false = resolved |
| `allergies` | what a user is allergic to | `UNIQUE (user_id, substance_key)` (a keyed fingerprint, since the name is encrypted); severity MILD/MODERATE/SEVERE |
| `medications` | medicines and supplements | `end_date` NULL = still taking; end not before start |
| `checkups_done` | screenings, visits and vaccines marked as done | `UNIQUE (user_id, check_key, done_on)`; optional `next_due` |
| `hospitals` | hospitals and their Hospital Code | code unique; added by `add_hospital.py` |
| `staff` | hospital staff accounts | `UNIQUE (hospital_id, username)`; role ADMIN/DOCTOR/NURSE/DESK; lockout columns |
| `access_requests` | a hospital's request (or break-glass) to see a patient's record | status PENDING/APPROVED/DENIED/REVOKED/BLOCKED; sections, hours, code hash, who decided, expiry |
| `access_log` | every look at a patient's record | append-only: no page edits or deletes it |
| `lookup_attempts` | MediLocker numbers looked up by staff | for the number-guessing throttle |
| `guardian_links` | guardians of a patient | `UNIQUE (patient_id, guardian_user_id)`; PENDING until accepted |
| `visit_records` | visit records written by doctors | `seal` = HMAC of the fields |
| `reported_history` | what the patient or a guardian told staff | who said it, relationship, who wrote it, who verified it |
| `consent_records` | every consent given or withdrawn (version 4.1) | append-only; purpose ACCOUNT/MEDILOCKER/REMINDERS, notice version, time |
| `grievances` | complaints to the grievance officer | reference `G-XXXXXXXX`; text and reply encrypted; OPEN/ANSWERED |
| `hospital_terms` | which hospital admin accepted which version of the hospital terms | staff can't use MediLocker before it |
| `rate_events` | per-address limits | keyed hash of the address, never the address; deleted after 2 days |
| `user_devices` | browsers a person signed in from | hashed marker; a new one triggers an email |
| `access_log_archive` | access log of deleted accounts | no identity, only a keyed hash; deleted after 1 year |
| `user_sessions` | signed-in browsers | hashed session id; logout deletes the row |
| `share_links`, `share_views` | read-only links for a doctor or carer, and each opening (5.0) | keyed hash of the link; label encrypted; expiry, PIN, revoked |
| `documents` | the document vault | file content encrypted (MEDIUMBLOB); title encrypted; type checked from the content |
| `dose_log` | doses ticked as taken | `UNIQUE (medication_id, day, slot)` |
| `result_reuse` | pilot measure: a result used instead of a repeat test | `UNIQUE (request_id, test_id)` |

New in version 2, on `users`: `recovery_hash`, `failed_logins`, `locked_until`. New in version 3: `smoking_status`, `blood_group` on `users`;
`weight_kg`, `waist_cm`, `cigarettes`, `alcohol_drinks` on `lifestyle_records`. New in version 3.2: `email`, `email_verified`,
`reminders_enabled`, `email_link_sent_at`, `last_reminder_at`. New in version 4: `locker_id` (unique), `abha_number`. New in version 4.1:
`locker_enabled`, `nominee_link_id`, `notice_version`, `totp_secret`, `totp_pending`, `totp_last_step`, `backup_hashes`, `login_code_hash`,
`login_code_expires` on `users`; the four `totp`/backup columns on `staff`; `substance_key` on `allergies`. Encrypted columns are wider
(VARCHAR(600) or TEXT), because ciphertext is longer than the text it hides; the forms still limit what you type. New in version 4.2:
`abha_address` on `users` (encrypted), `icd10_code` on `conditions` and `visit_records` (plain, so it can be searched), `hpr_id` on
`staff`. LOINC codes are not a column: they live in `standards.py`, so there is one place to change them. New in version 5.0:
`managed_by`, `handover_hash`, `handover_expires` on `users` (children's profiles); `is_sensitive` on `conditions` and `medications`;
`dose_times` on `medications`; `given_by_user_id` on `consent_records`.

### 5.2 The 48 tests (ids matter, the reference ranges use them)

@@TESTS_TABLE@@

Added in version 3:

| test_id | category | test_name | unit | reference range |
|---|---|---|---|---|
| 36 | Kidney | Creatinine | mg/dL | men 0.74–1.35, women 0.59–1.04 |
| 37 | Kidney | eGFR | mL/min/1.73m² | ≥ 60 |
| 38 | Kidney | Blood Urea Nitrogen (BUN) | mg/dL | 7–20 |
| 39 | Kidney | Urine Albumin-Creatinine Ratio | mg/g | ≤ 29.9 |
| 40 | Kidney | Uric Acid | mg/dL | men 3.4–7.0, women 2.4–6.0 |
| 41 | Liver | ALT (SGPT) | U/L | men 7–55, women 7–45 |
| 42 | Liver | AST (SGOT) | U/L | men 8–48, women 8–43 |
| 43 | Liver | Total Bilirubin | mg/dL | 0.1–1.2 |
| 44 | Liver | Albumin | g/dL | 3.5–5.0 |
| 45 | Liver | Alkaline Phosphatase | U/L | 44–147 |
| 46 | Thyroid | TSH | mIU/L | 0.4–4.5 |
| 47 | Thyroid | Free T4 | ng/dL | 0.9–1.7 |
| 48 | Blood Tests | C-Reactive Protein (CRP) | mg/L | ≤ 10 |

### 5.3 `sql/01_schema.sql`

@@FILE sql/01_schema.sql sql@@

### 5.4 `sql/02_reference_data.sql`

Categories, the 48 tests, the 58 reference ranges and the 82 guidance rows (the version 1 data plus the 13 tests of version 3).

@@FILE sql/02_reference_data.sql sql@@

Notes on the ranges:

- Ranges are typical published adult lab intervals and differ between labs. The app calls them "reference ranges", never "normal" or a diagnosis.
- Biotin (test 18) has no range on purpose. Lipid ranges start at age 20, so an 18- or 19-year-old sees "No range" for cholesterol.
- Gender OTHER uses an ALL row when there is one, otherwise the combined male and female range.
- Many Indian labs report **urea** rather than BUN: urea in mg/dL ÷ 2.14 = BUN. The unit tip on the form says so.
- The borderline bands (glucose, HbA1c, systolic BP, cholesterol, LDL, triglycerides) are in `BANDS` in `logic.py`, not in the database.

### 5.5 `sql/03_upgrade_existing.sql`

@@FILE sql/03_upgrade_existing.sql sql@@

### 5.6 `sql/04_upgrade_v3.sql`

Run once on a version 2 database, then run `02_reference_data.sql` again. Your current profile weight becomes the first point of your
weight history.

@@FILE sql/04_upgrade_v3.sql sql@@

### 5.7 `sql/05_upgrade_v3_2.sql`

@@FILE sql/05_upgrade_v3_2.sql sql@@

### 5.8 `sql/06_upgrade_medilocker.sql`

@@FILE sql/06_upgrade_medilocker.sql sql@@

### 5.9 `sql/07_upgrade_safe_hosting.sql`

@@FILE sql/07_upgrade_safe_hosting.sql sql@@

### 5.10 `sql/08_upgrade_standards.sql`

@@FILE sql/08_upgrade_standards.sql sql@@

### 5.11 `sql/09_upgrade_v5.sql`

@@FILE sql/09_upgrade_v5.sql sql@@

### 5.12 Useful queries

Reset a password for someone who lost their recovery code: the easy way is the script (run it in the `HealthPortfolio` folder; it asks for the new password, or press Enter for a temporary one, and prints a new recovery code):

```
python reset_password.py the_username
```

The same by hand: make a hash in the terminal:

```
python -c "from werkzeug.security import generate_password_hash as g; print(g('NewPass123'))"
```

Then in MySQL:

```sql
UPDATE users SET password_hash = 'PASTE_THE_LONG_STRING_HERE', failed_logins = 0, locked_until = NULL
WHERE username = 'the_username';
```

Unlock an account straight away: `UPDATE users SET failed_logins = 0, locked_until = NULL WHERE username = 'the_username';`

See who has a recovery code: `SELECT username, recovery_hash IS NOT NULL AS has_code FROM users;`

---

## 6. Python files

How they fit together: the browser asks for a page, a route in `app.py` reads the form and runs SQL through `db.py`, uses `logic.py` to work out statuses and check values, and returns a page built from a template.

### 6.1 `config.py`

@@FILE config.py python@@

Never upload this file. `.gitignore` already lists it. With `DEBUG` off, the app refuses to start while the secret key is still the placeholder.

### 6.2 `db.py`

@@FILE db.py python@@

### 6.3 `logic.py`

@@FILE logic.py python@@

### 6.4 `app.py`

@@FILE app.py python@@

### 6.5 `seed_demo.py`

@@FILE seed_demo.py python@@

### 6.6 `reset_password.py`

Only someone with access to the server and the database can run it, which is why it is safe without a recovery code.

@@FILE reset_password.py python@@

### 6.7 `report_reader.py`

Reads test values out of the text of a lab report. `read_report(text)` returns the values found, each with the line it came from and
a note when the unit was converted; `pdf_text(bytes)` gets the text out of a PDF with `pypdf`. The test names are regular expressions in
`ALIASES`, tried from the most specific to the most general, and `EXCLUDE` lists words that mean a line is not that test's plain result.

@@FILE report_reader.py python@@

### 6.8 `mailer.py`

@@FILE mailer.py python@@

### 6.9 `reminders.py`

@@FILE reminders.py python@@

### 6.10 `send_reminders.py`

@@FILE send_reminders.py python@@

### 6.11 `wsgi.py` and `Procfile`

@@FILE wsgi.py python@@

@@FILE Procfile text@@

`config_env.py` is used instead of `config.py` on a host (there is no `config.py` there):

@@FILE config_env.py python@@

`.do/app.yaml`, the DigitalOcean App Platform spec (section 4.7):

@@FILE .do/app.yaml yaml@@

### 6.12 `locker_logic.py`

The MediLocker rules, with no Flask or database: the Verhoeff check digit, Hospital Codes, roles and what each may do, request
sections, durations and states, the number-guessing limits, the HMAC seal, and the wording of the two emails.

@@FILE locker_logic.py python@@

### 6.13 `medilocker.py`

The MediLocker pages as a Flask *Blueprint* (endpoints start with `ml.`), registered at the bottom of `app.py`. Patient side: `/locker`,
`/locker/card`. Staff side: `/hospital/login`, `/hospital`, `/hospital/find`, `/hospital/request`, `/hospital/requests/<id>` (+ `/code`),
`/hospital/patient/<id>` (+ `/history`, `/visit`, `/history/<entry>/verify`), `/hospital/emergency`, `/hospital/staff`, `/hospital/reviews`.
`staff_required(*roles)` is the staff version of `login_required`.

@@FILE medilocker.py python@@

### 6.14 `add_hospital.py`

@@FILE add_hospital.py python@@

### 6.15 `fieldcrypt.py` (encryption at rest)

AES-256-GCM: a random 12-byte nonce for every value, so the same word encrypts differently each time, and a tag that makes any change
detectable. The stored form `enc1:k1:...` names the key, so keys can be changed one row at a time (`encrypt_data.py`). `blind()`
makes a keyed fingerprint so the database can still refuse a duplicate allergy without being able to read it. `db.py` calls
`decrypt_row` on every result, so the rest of the app reads plain text.

@@FILE fieldcrypt.py python@@

### 6.16 `twofactor.py` (two-step sign-in)

TOTP from RFC 6238, the standard every authenticator app uses: `HMAC-SHA1(secret, number of 30-second steps since 1970)`, cut down to
6 digits. The step that was used is stored, so a code can't be used twice. Backup codes are stored as keyed hashes and removed when used.

@@FILE twofactor.py python@@

### 6.17 `privacy.py` (DPDP Act rules)

@@FILE privacy.py python@@

### 6.18 `encrypt_data.py`, `grievances.py`, `purge_old_logs.py` (operator commands)

@@FILE encrypt_data.py python@@

@@FILE grievances.py python@@

@@FILE purge_old_logs.py python@@

### 6.19 `SECURITY.md`

@@FILE SECURITY.md markdown@@

### 6.20 `standards.py` (LOINC, UCUM, ICD-10, ABDM)

Codes are data in plain Python dictionaries, so they are easy to read, test and change. The LOINC check digit is the Luhn method
(the same idea as the MediLocker number's check digit, but a different, simpler scheme). This file contains content from LOINC
(https://loinc.org), copyright Regenstrief Institute, Inc. and the LOINC Committee, free under the LOINC licence.

@@FILE standards.py python@@

### 6.21 `fhir_export.py` (FHIR R4)

A FHIR Bundle is a JSON list of resources that point to each other by `urn:uuid:` ids. Empty values are removed before writing,
because FHIR does not allow empty strings or lists. Times carry a time zone, as FHIR requires.

@@FILE fhir_export.py python@@

### 6.22 `family.py` (family profiles and children's lockers)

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

### 6.29 `requirements.txt` and `.gitignore`

@@FILE requirements.txt text@@

@@FILE .gitignore text@@

---

## 7. HTML templates

Every page starts with `{% extends "base.html" %}`, which holds the top bar, the messages and the footer. Pages that use the shared pieces add `{% import "_macros.html" as ui with context %}` (the `with context` part is needed so the pieces can use `csrf_token()`).

Every form that changes data has `{{ ui.csrf() }}` inside it. Without it the server answers "This form has expired".

@@TEMPLATES@@

---

## 8. CSS and JavaScript

### 8.1 `static/css/style.css`

Design 6.0. All colours, sizes and corner radii are variables at the top, with a dark-mode set under `prefers-color-scheme: dark`. The sections follow the page: app shell (sidebar, top bar, tab bar), Today, lists, forms, buttons, tables, MediLocker, the hospital portal, motion and print. Bar widths use classes (`w0` to `w100`) instead of `style="width:…"`, because the Content-Security-Policy blocks inline styles.

@@FILE static/css/style.css css@@

### 8.2 `static/js/app.js`

The app works fully without JavaScript. This file only adds hints, confirmations and nicer error messages; the server checks everything again.

@@FILE static/js/app.js javascript@@

### 8.3 `static/js/sw.js` (the service worker)

@@FILE static/js/sw.js javascript@@

### 8.4 `static/favicon.svg`

@@FILE static/favicon.svg xml@@

### 8.5 `static/icons.svg` (design 6.0)

One file of line icons. A page shows one with `{{ icon('today') }}`, which writes `<svg><use href="/static/icons.svg#today"></svg>`; the icon takes the colour of the text around it.

@@FILE static/icons.svg xml@@

---

## 9. Testing

### 9.1 Automatic tests (no database needed)

```
python -m unittest discover tests -v
```

Expect `Ran 121 tests ... OK` (38 in `test_logic.py`, 14 in `test_report_reader.py`, 8 in `test_reminders.py`, 14 in `test_locker_logic.py`,
10 in `test_fieldcrypt.py`, 7 in `test_twofactor.py`, 6 in `test_privacy.py`, 11 in `test_standards.py`, 11 in `test_v5.py` (and `test_locker_logic.py` now 16); pypdf prints one "EOF marker not found" warning during the broken-PDF test, which is expected). They cover number parsing (including `5,4` versus `7,200`), ages and leap years, usernames and passwords, ranges (gender, OTHER, age bands, one-sided), status limits, severity, unit warnings, lifestyle checks and chart edge cases, and (new in version 3) borderline bands, the Framingham risk against the paper's worked example, CKD-EPI eGFR, condition matching ("prediabetes" is not diabetes), personal weight, waist and alcohol targets, and the check-up rules.

@@FILE tests/test_logic.py python@@

`tests/test_report_reader.py` checks lab names, skipped lines, numbers inside names (25-OH, 3rd generation), every unit conversion,
urea to BUN, "< 0.5" values, report dates (collection date beats the date of birth) and damaged files:

@@FILE tests/test_report_reader.py python@@

`tests/test_reminders.py` checks the counts, the once-a-week rule, that a reminder never names a test or medicine, and the email check:

@@FILE tests/test_reminders.py python@@

`tests/test_locker_logic.py` checks that the check digit catches every single-digit typo and neighbour swap (on 100 random numbers),
number and code formats, roles, request states at the exact 15-minute and expiry boundaries, the throttle, that a code only works
for its own request, and that the seal notices a change to any field:

@@FILE tests/test_locker_logic.py python@@

`tests/test_fieldcrypt.py` checks round trips (also Hindi text and 2000 characters), that the same text encrypts differently each
time, that a changed or wrongly keyed ciphertext is refused, key rotation, the blind index and bad keys:

@@FILE tests/test_fieldcrypt.py python@@

`tests/test_twofactor.py` checks the official RFC 6238 test values, the time window, that a code works only once, wrong input and
backup codes:

@@FILE tests/test_twofactor.py python@@

`tests/test_privacy.py` checks notice versions, retention and reply dates, the keyed subject hash, grievance references and checks:

@@FILE tests/test_privacy.py python@@

`tests/test_standards.py` checks that all 48 tests have a well-formed LOINC code (check digit, no duplicates), ICD-10 rules, that the
listed condition names still trigger the app's condition groups, ABHA address, HFR and HPR formats, the consent record, and the FHIR
builder (resource order, references, LOINC and UCUM, ranges, escaped text, time zones) and reader:

@@FILE tests/test_standards.py python@@

`tests/test_v5.py` checks the Apple Health and CSV readers (steps added up, pounds to kg, time asleep only, bad and hostile files),
120/80 and the unit menu, trend lines, document types from their first bytes, small-number hiding in the statistics, and Hindi:

@@FILE tests/test_v5.py python@@

Two developer tools check the standards against the outside world: `python dev/verify_codes.py` (LOINC online, and
`--who-pdf FILE` for WHO's ICD-10 Volume 1) and `python dev/validate_fhir.py FILE.json` (FHIR data model; needs
`pip install fhir.resources`). For the NRCeS ABDM profiles themselves, the official HL7 validator (Java) can be run with the
`ndhm.in` package.

The scenario tests and the attack suite run the whole app (developer tools, kept next to the project in `dev/`):
`python dev/e2e.py` (527 checks) and `python dev/attack_suite.py` (445 checks). Both run on a fresh SQLite stand-in, or on a
throwaway MySQL database, as their first lines explain.

### 9.2 Manual checklist

Log in as `demo_asha` (password `Demo1234`) unless the row says otherwise.

| Area | Do this | Expected |
|---|---|---|
| Static files | Open `127.0.0.1:5000/static/css/style.css` | The CSS text |
| Register | Same username in different capitals | "That username is already taken" |
| Register | Date of birth one day short of 18 | Error about 18+ |
| Register | Valid form | Recovery code page; refreshing it does not show the code again |
| Login | 5 wrong passwords, then the right one | "Too many failed attempts. Please wait 15 minutes" |
| Forgot password | Username + recovery code typed in lower case without dashes | Step 2 "Choose a new password" for that username |
| Forgot password | On step 2 type two different passwords | Error, and you stay on step 2 (no need to retype the code) |
| Forgot password | Finish step 2, then try the old code again | Password changed and new code shown; the old code is "not correct" |
| Recovery code page | Try to press Continue before ticking the box | Nothing happens until it is ticked; Download .txt saves the code |
| Lab report | Results → **+ Add a full lab report**; type Hemoglobin 11, press Enter, type `5,4` | Enter moves to RBC; 11 shows Low; `5,4` shows "Use a dot" |
| Lab report | Press Save report with that `5,4` still there | "1 value needs fixing ... Nothing has been saved yet"; typed values stay |
| Lab report | Correct it to 5.4, add HDL = 1.2, Save | HDL row turns yellow (looks like mmol/L); Save anyway saves all |
| Lab report | After saving | Summary message; Results shows only that date; "Edit this report" refills the values |
| Lab report | Type a value, then click Today | Browser asks whether to leave the page |
| Idle logout | Leave the app for over an hour, then click a page | Logged out with a message; after logging in you land on that page |
| Protected pages | Logged out, open `/history?test_id=22` | Login page; after logging in you land on that history page |
| Results | Platelet Count = 250 | Live hint says multiply by 1,000; saving asks "Save anyway" |
| Results | Body Temperature = 98.6 | Refused with the °F to °C formula |
| Results | Vitamin D = 15 dated yesterday | Saved, LOW, "An alert was created" |
| Results | Vitamin D = 40 today | "1 earlier alert was closed" |
| Results | Delete today's Vitamin D | "Your previous result ... its alert is open again" |
| Results | Vitamin D again for yesterday with a new value | Asks before replacing; then "The alert for this test was updated" |
| Results | Edit a result to the date of another result of the same test | "You already have a ... result on ..." |
| Results | Filter Status = High, open page 2 | Filter stays on |
| History | Choose a test with 2+ results, then a lifestyle measure | Both charts and tables; both choices stay selected |
| Lifestyle | Log sleep only, then steps only, same date | One row with both values |
| Lifestyle | Sleep 20 and exercise 300 | "cannot be more than 24 hours" |
| Lifestyle | Edit a day, empty the sleep box | Sleep removed for that day |
| Profile | Change gender to Male (Asha's hemoglobin 12.6) | A new hemoglobin alert appears; change back and it closes |
| Profile | Change password while logged in on a second browser | Second browser is sent to the login page |
| Profile | Delete account without typing DELETE | Refused |
| Alerts | Resolve all | Badge in the menu disappears |
| Report | Print | Only the report prints (no menu or buttons) |
| Logout | Log out, press Back | The page is not shown from cache |
| Mobile | Narrow the browser below 1024 px | The sidebar turns into a tab bar at the bottom (Today, Results, My record, MediLocker, More); forms become one column; nothing scrolls sideways except wide tables |
| Design 6.0 | Open More on a phone | Grouped list of everything else, each row with a one-line explanation |
| Design 6.0 | Switch the computer or phone to dark mode | Dark backgrounds; coloured badges and icons stay readable |
| Design 6.0 | Press Tab on any page | A blue ring shows where you are; "Skip to content" appears first |
| Design 6.0 | Hospital portal on a phone | Brand, Two-step and Log out on one line, the menu on a scrolling row below |
| My record | Add the allergy "penicillin" twice (any capitals) | Second time: "already in your allergies" |
| My record | Add the condition "Type 2 diabetes", open Check-ups | "HbA1c for diabetes control", kidney check and flu vaccine appear |
| My record | Mark the condition resolved | Those items leave the plan |
| My record | Add a medicine, then "Stopped today" | It leaves "Taking now", but stays in the table |
| Check-ups | As `demo_ravi`, open Values used under the heart risk | Amlodipine counts as blood pressure medicine; smoking "no" (former smoker) |
| Check-ups | Profile → Smoking: Smoke now, back to Check-ups | The risk goes up |
| Check-ups | Mark Dental done with a next date before the done date | "The next date must be after the date it was done" |
| Results | As `demo_ravi`, fasting glucose 112 today | Borderline badge; alert MEDIUM "In the prediabetes range" |
| Results | Then 140 for the same day | Alert HIGH "In the diabetes range"; Check-ups asks to confirm within a month |
| Lifestyle | Log today's weight | Profile weight and BMI change; History → Weight shows the healthy range from your height |
| History | As `demo_ravi`, LDL Cholesterol | "Medicine changes during these results: Atorvastatin 10 mg started ..." |
| History | As `demo_ravi`, Creatinine | Estimated GFR line under the cards |
| Read a report | Results → "Read the values from the PDF", upload `dev/sample_lab_report.pdf` (make it with `python dev/make_sample_report.py`) | "20 values were read"; report date is the collection date; glucose shows "converted from 5.6 mmol/L" |
| Read a report | Open "What was read, line by line" | Each value next to its line; no VLDL, ratios or direct bilirubin |
| Read a report | Press Save report | The normal lab report summary; the conversion notes are in the remarks |
| Read a report | Upload a photo or a scanned PDF | "This PDF has no text in it ... cannot read scans yet" (a photo: "not a PDF") |
| Read a report | Paste "SGPT 61 U/L" only | 1 value read; "No sample date was found" |
| Reminders | Profile → Email and reminders: your address, tick reminders, Save | "We sent a confirmation link"; without a mail server the email is in `HealthPortfolio/outbox` |
| Reminders | Open the link from that `.eml` file (any browser, even logged out) | "Email confirmed"; Profile shows Confirmed · reminders on |
| Reminders | As `demo_ravi` with a confirmed email: `python send_reminders.py --dry-run` | One email in `outbox` with numbers only, a link to /checkups and a stop link |
| Reminders | Run `python send_reminders.py` twice | First run sends (or saves) one; the second says "too soon" |
| Reminders | Open the stop link | Asks first; after pressing the button reminders are off |
| Install | Open `/manifest.webmanifest` and `/healthz` | The app's details with 3 icons; "ok" |
| Install | Browser DevTools → Application → Service workers | `/sw.js` active; Cache storage has only /offline and /static files |
| Production | `waitress-serve --listen=127.0.0.1:8000 wsgi:app` with `FLASK_DEBUG=0` | App at http://127.0.0.1:8000 (no debugger) |
| MediLocker | As `demo_ravi`, open MediLocker | Number, QR code, a signed visit from City Care Hospital, Asha as guardian, who opened the record |
| MediLocker | In a private window: `/hospital/login`, code `DEMOCITY`, `demo_desk` / `Demo1234`; Find patient with Ravi's number | Only "R***, Male, 58"; change one digit: "typing mistake" |
| MediLocker | Send a request with Lab results ticked | "Waiting for the patient"; Ravi's dashboard shows the blue banner |
| MediLocker | As Ravi press Approve; as `demo_doctor` open the record | Summary and Lab results tabs only; Ravi's page lists each look |
| MediLocker | As `demo_desk` open the record address | "Not allowed": desk staff never see records |
| MediLocker | As `demo_doctor` add a visit record; Ravi presses End access now | The visit appears in Ravi's locker, signed; the doctor's next click says the access is not open |
| MediLocker | Give Ravi a confirmed email (Profile), send a new request | The code is in `outbox/`; typing it on the request page opens access; 5 wrong codes block it |
| MediLocker | As `demo_doctor`: Emergency access, confirmer `demo_nurse` / `Demo1234` | Summary only for 4 hours; Ravi and Asha see a red banner; `demo_admin` sees it under Reviews |
| MediLocker | `python add_hospital.py "Test Hospital" Pune t_admin "Test Admin"` | Prints a code and a temporary password; the first login asks for a new password, then two-step sign-in, then the hospital terms |
| Safe hosting | Profile → Two-step sign-in → Set up; scan the QR code with an authenticator app; type its code | "Two-step sign-in is on" and 10 backup codes, shown once |
| Safe hosting | Log out and in again | After the password: "Enter your sign-in code"; the app's code (or a backup code, once) opens the dashboard |
| Safe hosting | `/hospital/login` as `demo_doctor` | The code page; `python ../dev/demo_code.py` prints the demo code |
| Safe hosting | Footer → Privacy notice; Profile → Your data rights | The notice; what you agreed to, Switch MediLocker off, Download everything, nominee, grievance |
| Safe hosting | Switch MediLocker off; as `demo_desk` find that number | "No MediLocker has this number"; switching on again needs the tick |
| Safe hosting | File a grievance; `python grievances.py list`; `python grievances.py reply G-... "Answer"` | Reference number; the answer appears on Your data rights |
| Safe hosting | In MySQL: `SELECT substance FROM allergies LIMIT 3;` | `enc1:k1:...`, not the allergy names |
| Safe hosting | `python ../dev/backup_db.py`, then `python ../dev/restore_db.py dev/backups/FILE.sql.enc --check` | An encrypted `.sql.enc` file; the check shows its tables |
| Standards | My record → Add a condition: type "Asthma", choose J45.9 | The condition shows a small `J45.9` badge |
| Standards | Your data rights → Download your health record as FHIR | A `.json` file; `python ../dev/validate_fhir.py FILE` says 0 problems |
| Standards | Results → Read a lab report → choose that `.json` file | The lab report form filled in, "From a FHIR file", nothing saved yet |
| Standards | As `demo_doctor`, open an approved record → Download for your system (FHIR) | Only the approved sections; the patient's page lists the download |
| Standards | MediLocker → a request → "consent record (ABDM format)" | JSON with purpose CAREMGT, the hiTypes and the expiry |
| Version 5 | Results → Add one result: Systolic, `130/85` | Both blood pressure values are saved |
| Version 5 | My record → mark a condition Private; a hospital opens history | Hidden, unless the approval ticked "also show records I marked private" |
| Version 5 | Profile → Family → add a child; switch to the child | A bar says whose record is open; the child has a MediLocker number |
| Version 5 | MediLocker → Share with a doctor or carer → make a link, open it in a private window | Read-only sections; the Share page counts the opening |
| Version 5 | My record → Documents → upload a PDF | Stored encrypted; downloads unchanged; a hospital sees it only with "documents" |
| Version 5 | Lifestyle → Import from a phone app → an Apple Health `export.zip` | A preview, then empty days filled in |
| Version 5 | Add a medicine with Morning ticked; open the dashboard | "Today's medicines" with Mark taken |
| Version 5 | Footer → हिन्दी | Menu, log-in, MediLocker and the privacy notice in Hindi |
| Version 5 | `/hospital/pilot` as `demo_admin`; `python public_stats.py` | Pilot counts; an anonymised report with "<5" for small numbers |

---

## 10. Edge cases the app handles

| Situation | How it is handled | Where |
|---|---|---|
| Value typed with spaces, thousands commas (`7,200`), a decimal comma (`5,4`), `1e3`, `+5`, `NaN`, 25 digits | Spaces and real thousands commas removed; `5,4` refused with "use a dot" (it would otherwise become 54); only plain digits and one dot; over 20 characters refused | `clean_number`, `parse_decimal` |
| Lab report with one bad value among many | Nothing saved, every typed value kept, bad rows marked | `lab_report` |
| Lab report saved halfway (crash, database stops) | One transaction: all results or none | `save_result` + one `commit` |
| Lab report re-saved with the same values | "Nothing changed"; no duplicate work | `lab_report` |
| Lab report form posted with unknown test ids (`v-999`) | Ignored: only the 35 known tests are read | `lab_report` |
| "Save anyway" on a lab report after a value was changed | Asks again: the confirmation is a fingerprint of the exact values | `bulk_confirm_key` |
| Leaving the lab report with unsaved values | Browser asks first | `app.js` (`data-unsaved`) |
| Recovery step 2 opened without step 1, after 10 minutes, or after the code changed | Sent back to step 1 | `reset_ticket` |
| Left logged in on a shared computer | Logged out after 60 minutes without activity | `login_required` |
| Lost recovery code | Admin runs `reset_password.py` | `reset_password.py` |
| Steps "7.5" or "١٢" (other digit sets) | Whole numbers 0–9 only | `parse_int` |
| Impossible values (temperature 98.6 °C, HbA1c 48 %, hematocrit 0.42) | Refused with a conversion hint | `HARD_LIMITS` |
| Wrong unit (platelets 250, glucose 5.5, cholesterol 5.2) | "Save anyway?" with a conversion tip | `unit_warning` |
| Result exactly on a limit | In range (limits inclusive) | `classify` |
| One-sided range (folate, HDL) or minimum 0 (lipids) | Missing limit skipped; shown as ≥ / ≤ | `classify`, `range_text` |
| Gender OTHER | ALL row, else combined male/female range, marked * | `pick_range` |
| Age changes the range (ferritin at 51, lipids at 20) | Age on the **test date** is used | `evaluate` |
| Test date in the future, before birth, invalid | Refused | `read_result_form` |
| Same test, same date | Asks before replacing; "Save anyway" only works for the exact values shown | `confirm_key` |
| Edit moves a result onto a taken date | Refused | `edit_health_record` |
| Newest result deleted | Previous result's alert reopens | `refresh_test_alerts` |
| Back-dated result | Does not touch alerts; message says why | `store_result` |
| Older result edited to normal | Its stale alert is removed | `refresh_test_alerts` |
| Gender or birth date changed | All alerts re-checked | `refresh_all_alerts` |
| Old alerts from before `record_id` existed | Closed when that test gets a newer result | `refresh_test_alerts` |
| Birth date moved after existing entries | Refused | `profile` |
| 29 February birthdays, 18th birthday today | Correct age; date picker allows exactly 18 | `calc_age`, `latest_adult_dob` |
| Unknown username vs wrong password | Same message and same delay | `login` |
| Brute-force guessing (password or recovery code) | 5 tries, then 15-minute lock | `record_failed_attempt` |
| Recovery code typed in lower case, spaces, no dashes | Accepted | `normalise_code` |
| Password changed or account deleted while logged in elsewhere | Other sessions logged out | `login_required` |
| Form sent from another site, or after the session expired | Refused with a friendly page | `check_csrf` |
| `?next=//evil.com` after login | Ignored | `safe_next` |
| Opening or deleting another user's result by changing the id in the URL | 404 / not found (every query filters by `user_id`) | all routes |
| Unknown History measure (`?metric=evil`) | Ignored: only 4 whitelisted column names reach SQL | `LIFESTYLE_METRICS` |
| Double click on Save | Button disabled after the first click | `app.js` |
| JavaScript off | Everything still works; filters show a button | templates |
| MySQL stopped or wrong password | Friendly error page within 5 seconds | `database_error` |
| Page number too big, bad filter values | Clamped or ignored | `paginate` |
| Lifestyle: sleep + exercise over 24 h; partial day | Refused; later entries fill in the empty boxes | `lifestyle_page` |
| Chart with 1 point, equal values, several on one day, huge numbers | Drawn without dividing by zero | `build_chart` |
| No data yet on any page | Helpful empty state with a link to add data | templates |

---

## 11. Troubleshooting

| Problem | Likely cause and fix |
|---|---|
| "Database problem" page | MySQL is not running, or `config.py` has the wrong password. With `DEBUG` on, the page shows the exact error. Test with `mysql -u root -p`. |
| `Unknown column 'recovery_hash'` / `'failed_logins'` / `'locked_until'` | Run `sql/03_upgrade_existing.sql` (section 4.3 A). |
| `Unknown column 'record_id'` | Version-1 Script E was never run. On a version-1 database run it first; on a new computer use `01_schema.sql`. |
| "This form has expired or came from another site" | The page was open a long time or the secret key changed. Refresh and try again. A custom form without `{{ ui.csrf() }}` also causes it. |
| `jinja2 ... 'csrf_token' is undefined` inside a macro | The page imports `_macros.html` without `with context`. |
| Error 1175 "safe update mode" in MySQL Workbench | Workbench blocks some UPDATEs. Run the script from the command line, or Edit → Preferences → SQL Editor → untick "Safe Updates" and reconnect. |
| `Duplicate column name` running 03 | Already upgraded. Harmless. |
| Special characters (µ, °, –) look like `Âµ` | Run 02 with `--default-character-set=utf8mb4`, then run it again (it is safe to repeat). |
| Locked out of your own account | Wait 15 minutes, or run the unlock query in section 5.6. |
| `SystemExit: 3` in VS Code | Started through the debugger. Run `python app.py` in the terminal. |
| `TemplateSyntaxError` | A template is missing `{% endblock %}`, or `{% extends %}` is not the first tag. |
| Page looks unstyled | `static/css/style.css` is in the wrong folder, or the browser cached an old copy: press Ctrl+F5. |
| `RuntimeError: Put a real SECRET_KEY` | `FLASK_DEBUG` is `0` and the key is still the placeholder. Set a real key. |
| `No DATA_KEYS set` / `A data key must be 32 random bytes` | Version 4.1 needs a data key: `python encrypt_data.py --new-key`, paste it into `config.py` (4.2). |
| Text shows `[unreadable: changed in the database, or the wrong data key]` | The value was edited directly in the database, or `config.py` has a different key than the one that encrypted it. Put the old key back (as `k1`). |
| Lost the phone with the authenticator app | Use a backup code. No backup codes left: a patient's operator runs `python reset_password.py USERNAME --reset-2fa`; for staff, the hospital admin presses Reset two-step (or `reset_password.py --staff CODE USERNAME`). |
| Codes from the app are always "not right" | The phone's clock is off: set the time to automatic. |
| "Too many attempts from your network" | 20 failed logins (or 5 new accounts) from one address; wait 10 minutes (an hour for new accounts). |

---

## 12. Viva talking points

- **Architecture:** browser → Flask route (`app.py`) → SQL through `db.py` → calculations in `logic.py` → Jinja template → HTML. Keeping `logic.py` and `report_reader.py` free of Flask and SQL is what lets 52 tests run without a database.
- **One connection per request:** `db.get_db()` opens it on first use and keeps it in `g`; `teardown_appcontext` rolls back anything not committed and closes it, so a crash never leaves half-saved data.
- **Passwords:** only a salted hash is stored (`generate_password_hash`). The recovery code is hashed the same way, so even someone who reads the database cannot reset a password.
- **SQL injection:** every value uses `%s` placeholders. The two places that build SQL text (History's column name, Alerts' filter) only use fixed values from the code, never from the user.
- **CSRF:** each session gets a random token; every POST form sends it back, and `check_csrf` compares it with `secrets.compare_digest`. A form on another site cannot know it. `SameSite=Lax` cookies add a second layer.
- **Sessions:** the cookie is signed with `SECRET_KEY` and `HttpOnly`. It also holds the last 16 characters of the password hash, so changing the password logs out every other device.
- **Brute force:** 5 wrong tries lock the account for 15 minutes. Unknown usernames still run a hash check so the timing does not reveal which usernames exist.
- **Authorisation:** every query includes `user_id = session user`, so changing an id in the URL cannot reach someone else's data.
- **Reference ranges:** chosen by test, gender (own gender beats ALL; OTHER gets a combined range) and age on the test date. Status is calculated, not stored.
- **Alerts** follow the newest result per test, and `refresh_test_alerts` is the single place that keeps them consistent after any save, edit, delete or profile change.
- **Input checking happens twice:** HTML attributes and JavaScript give instant feedback; the server checks again because a browser can be bypassed.
- **Lab report = one transaction:** every result is saved with `save_result` (no commit), then one `commit()`. If anything fails, `close_db` rolls back, so a report is never half saved.
- **Unit mistakes** are the most common real error with lab values, so the app refuses impossible values and asks for confirmation on implausible ones.
- **Content-Security-Policy** allows scripts and styles only from the app's own files, which blocks injected scripts even if one got onto a page.
- **Email links are signed, not stored:** the confirmation and stop links are made with `itsdangerous` and the app's `SECRET_KEY`, so they cannot be guessed or changed; the confirmation link also expires after 3 days and stops working if the address changes.
- **Reminders leak nothing:** an email says how many things are due, never what they are; the service worker never stores a health page; both follow the same rule as `Cache-Control: no-store`.
- **Accessibility:** labels on every field, status shown in words and arrows (not only colour), keyboard focus outlines, skip link, works with JavaScript off.
- **Calculated values are checked against published examples:** the Framingham formula reproduces the paper's worked example (10.5%), and eGFR uses the race-free CKD-EPI 2021 equation recommended by the US National Kidney Foundation.
- **Check-up rules are code, not data:** `checkup_plan()` in `logic.py` is a pure function of age, sex, results, conditions and what was marked done, so every rule has a unit test.
- **MediLocker consent model:** a number and a Hospital Code are identifiers, not secrets, so approval by the patient or a guardian (in the app, or a one-time code bound to that one request) is what opens a record; access is limited to chosen sections and hours, logged, and revocable. Break-glass is the only exception, and it needs two people, a written reason, notification and review.
- **Check digits:** Verhoeff (as in Aadhaar) rather than Luhn, because Luhn misses some neighbour swaps (09 ↔ 90) and Verhoeff misses none.
- **Tamper evidence without a blockchain:** an HMAC with the server's secret key over each visit record's fields; changing a field in the database without the key cannot produce a matching seal.
- **Encryption at rest (4.1):** AES-256-GCM, a fresh nonce per value, the key outside the database; GCM's tag makes tampering
  visible. Encrypted text can't be searched or sorted by SQL, so sorting moved to Python and duplicate allergies use a keyed
  fingerprint (a *blind index*). Numbers stay plain because charts and ranges need them: a trade-off stated in `SECURITY.md`.
- **Two-step sign-in (4.1):** TOTP is an HMAC of a shared secret and the time; the server stores the last step used, so a code
  can't be replayed. Between the two steps the browser holds only a 5-minute ticket; nothing opens until the code is right.
- **DPDP Act (4.1):** notice, consent per purpose with its version, withdrawal as easy as consent, access/correction/erasure,
  a nominee, grievances in 90 days, logs kept a year without identity, breach report to the Board in 72 hours.
- **Testing like an attacker (4.1):** the attack suite reads the app's own route list, so a new page is tested automatically; its first
  run found that a copied session cookie still worked after logout, fixed with a server-side session list.
- **Standards (4.2):** codes make data portable: LOINC says *which test*, UCUM *which unit*, ICD-10 *which diagnosis*, FHIR *how it
  is packaged*. India's ABDM uses FHIR R4 with NRCeS profiles, so a FHIR file is what a hospital system or an ABHA app can read.
  Codes were verified against the real lists, not typed from memory: the check found one wrong code during development
  (vitamin E is 1823-4, not 1823-5).
- **Family profiles (5.0):** one login, several records: the session holds who is being looked after, and every request checks the
  child still belongs to the parent and is under 18. At 18 the young person takes over with a one-time code, so a parent can't keep an
  adult's record. Children's results show "no range" because the app's ranges are for adults.
- **Sharing safely (5.0):** a share link is a bearer token, so it expires, can be ended, can need a PIN, is stored only as a keyed hash,
  never shows private records, and every opening is listed for the patient.
- **Files are the riskiest input (5.0):** uploads are recognised by their first bytes, not their name, stored encrypted, and only ever
  downloaded as attachments with a sandboxing Content-Security-Policy, so a disguised web page can't run.
- **Anonymised is not just "no names" (5.0):** small groups can identify people, so every count under 5 is hidden.
- **Limits to state honestly:** ranges vary between labs; the app gives general information, not a diagnosis; Framingham can underestimate risk for South Asian people; screening intervals follow general guidance that a doctor may change; the recovery code is only as safe as where the user keeps it.

---

## 13. Roadmap

| # | Step | Result |
|---|---|---|
| 1 | ~~Add a full lab report in one go~~ | Done in version 2.1 |
| 2 | ~~Blood pressure as one entry (120/80)~~ | Done in version 5.0 |
| 3 | ~~Unit choice on the form (mmol/L or mg/dL)~~ | Done in version 5.0 (the PDF reader's conversions) |
| 4 | ~~Prediabetes bands for glucose and HbA1c~~ | Done in version 3 (also BP, cholesterol, LDL, triglycerides) |
| 5 | Route tests with Flask's test client and a test database | Every page tested automatically |
| 6 | ~~Deployment~~ | Ready in version 3.2 (waitress, proxy, HSTS, health check, guide 4.6); choosing the host is up to you |
| 7 | Several readings a day (home BP and glucose) | A time and context per result instead of one result per test per day |
| 8 | ~~Read lab reports from a PDF~~ | Done in version 3.1; photos and scans need OCR (for example Tesseract), still to do |
| 9 | ~~Reminders and a phone app~~ | Done in version 3.2 (weekly email, installable web app); phone push notifications and daily medicine-dose reminders still to do |
| 10 | ~~Share with a doctor or carer; family profiles~~ | Done in version 5.0 (share links, family profiles, children's lockers, handover at 18) |
| 11 | Standards and sync | LOINC codes on tests, FHIR export, import from phone health apps, ABDM integration |
| 12 | ~~MediLocker phase 1~~ | Done in version 4.0 (local demo: consent, scoped view, log, guardians, break-glass, signed records) |
| 13 | ~~MediLocker phase 2~~ | Done in version 4.1 (encryption at rest, two-step sign-in, DPDP notice and consent, rights, grievances, limits, attack suite). Still needed before real patients: an independent penetration test and a legal review |
| 14 | ~~MediLocker phase 3~~ | Done in version 4.2 (LOINC, UCUM, ICD-10, FHIR R4 export and import, ABHA address, HFR/HPR IDs, ABDM-style consent records). Still to do: the live ABDM sandbox (below) |
| 14a | ABDM sandbox | Register at sandbox.abdm.gov.in as an organisation, get the client ID and secret from NHA, then: ABHA sign-in and verification, HFR/HPR look-ups, act as an HIU (hospitals ask through the consent manager) and an HIP (share FHIR bundles encrypted with ECDH), then the sandbox exit (security audit) |
| 15 | MediLocker phase 4 | Prepared in version 5.0 (pilot kit, pilot measures, anonymised statistics, children's lockers). Still to do: the actual pilot, ABDM certification |
| 16 | Later | OCR for scanned reports (needs Tesseract), SMS and push notifications (paid or need hosting), more pages in Hindi and other Indian languages, PM-JAY links |
