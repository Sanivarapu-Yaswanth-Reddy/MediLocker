# Security of MediLocker (version 5.0)

This file says what the app protects, from whom, how, what was tested, and what is still
missing. It also has the steps to follow if data is ever exposed. Keep it up to date when
the app changes.

## 1. What we protect

| Asset | Where | Why it matters |
|---|---|---|
| Health records: results, conditions, allergies, medicines, check-ups, notes | MySQL | Sensitive personal data; wrong data can harm treatment |
| MediLocker: requests, access log, hospital visit records, history told in person | MySQL | Who saw what, and what hospitals wrote |
| Accounts: password hashes, recovery-code hashes, authenticator secrets | MySQL | Lead to everything else |
| Secrets: `SECRET_KEY`, `DATA_KEYS`, MySQL password | `config.py` or host environment | Sign sessions, encrypt data, open the database |
| Backups | `dev/backups/*.sql.enc` | A full copy of everything above |
| Documents | `documents` table, encrypted | Scans, prescriptions and discharge papers: often the most sensitive files |
| Share links and children's profiles | `share_links`, `users.managed_by` | A link or a parent's account opens someone else's record |

## 2. Who might attack, and how

| Who | What they might try | Main defences |
|---|---|---|
| Someone on the internet | Guess or spray passwords, steal sessions, inject SQL or scripts, forge forms | Lockout after 5 tries; per-address limits; two-step sign-in; CSRF tokens; parameterised SQL; auto-escaped pages; strict CSP |
| Another patient | Open or change someone else's data by changing ids in links | Every query checks the owner (`user_id = %s`); tested for every id route |
| Hospital staff | Browse patients, open records without consent, stay in after leaving | Patient approval per request; limited sections and time; desk can't view; lookup throttle; access log the patient sees; admin watch list; accounts switched off by the admin |
| Another hospital | Use a grant meant for someone else | Every request, record and action is checked against the staff member's own hospital |
| A thief with a database copy or backup | Read health data | Health text encrypted with AES-256-GCM; key kept apart from the database; backups encrypted |
| Someone with database access who edits records | Change a diagnosis | Visit records sealed (HMAC): a change shows "Changed after signing!"; encrypted text that was changed won't decrypt |
| Someone who copies a session cookie | Stay logged in after the person logs out | Server-side session list: logout and idle timeout delete it, so the copy stops working |
| Someone who gets a share link | See more, or for longer, than meant | Chosen sections only, never private records, expiry, optional PIN (5 tries), the patient sees every opening and can end it; only a keyed hash is stored |
| Someone uploading a hostile file | Run a script through a "PDF", or attack the XML reader | Type checked from the first bytes (PDF, JPEG, PNG only), 6 MB limit, files encrypted and served only as attachments with `sandbox` CSP; Apple Health XML read with `defusedxml` |
| A parent after their child turns 18 | Keep reading an adult's record | At 18 the parent can no longer open the profile; the young person claims it with a one-time code and decides whether the parent stays as a guardian |

## 3. Controls, by area

- **Sign-in.**
  - Passwords are stored with werkzeug's scrypt hashing.
  - An account locks for 15 minutes after 5 failed tries.
  - Each network address may fail 20 times in 10 minutes.
  - Two-step sign-in uses an authenticator app (TOTP, RFC 6238). Each code works once. There are 10 one-time backup codes and an emailed-code fallback.
  - Two-step sign-in is required for hospital staff and optional for patients.
  - A sign-in from a new browser is emailed to the person.
- **Sessions.**
  - Cookies are signed, HttpOnly and SameSite=Lax, and Secure on https.
  - Login starts a fresh session, so a session planted beforehand is useless.
  - Each session has a row on the server, and logout deletes it.
  - Idle logout is after 60 minutes for patients and 30 minutes for staff.
  - Changing the password logs out every other browser.
- **Requests.**
  - Every form carries a CSRF token.
  - Redirects after login stay on this site.
  - Uploads are limited to 6 MB and other forms to 256 KB.
  - Every response carries security headers: CSP with no inline scripts or styles, X-Frame-Options DENY, nosniff, no-store for every page except static files, and HSTS on https.
- **Data.**
  - All SQL is parameterised. Table and column names come only from fixed lists in the code.
  - Health text is encrypted at rest (`fieldcrypt.py`). A keyed fingerprint lets the database refuse duplicate allergies without reading them.
- **MediLocker.**
  - A hospital sees a record only after the patient (or a guardian) approves: in the app, or with a 6-digit code emailed for that one request. The code allows 5 tries and lasts 15 minutes.
  - Access covers only the approved sections, and only for the approved time.
  - Break-glass access needs a second staff member's password and authenticator code. It opens only the emergency summary, for 4 hours, and the admin reviews it.
  - Unknown numbers are throttled.
  - Staff can make at most 30 requests an hour.
  - There is an append-only access log.
- **Privacy law (DPDP Act 2023, Rules 2025).**
  - A versioned privacy notice.
  - Consent records for each purpose, and withdrawal as easy as giving consent.
  - A full data download.
  - Correction and erasure.
  - A nominee.
  - Grievances with a reference number and a 90-day answer.
  - Access logs of deleted accounts are kept for one year without identity, then purged (`purge_old_logs.py`).
  - Hospital terms that an admin accepts.

## 4. Test results (7 Dec 2026, version 5.0)

Version 5.0 results: **445 attack checks, 0 findings** (SQLite; 439 on MySQL), 527 scenario checks and 121 unit tests pass on SQLite
and MySQL. The attack suite now also tries other people's documents, share links, children's profiles and doses, disguised and
oversized uploads, forged "acting for" cookies and guessed share links. bandit: 0 high; its XML warnings were fixed by switching
to `defusedxml`; the remaining SQL warnings were reviewed (names from fixed lists only). pip-audit: no known vulnerabilities
(defusedxml 0.7.1 added). The table below is from version 4.1.

### Version 4.1 results

| Test | Result |
|---|---|
| `dev/attack_suite.py`: every route found from the app; anonymous access, cross-session access, CSRF on every POST, other people's data (IDOR) across patients and hospitals, SQL and script injection, open redirects, session fixation, cookie reuse after logout, headers, error pages, upload size, lockouts, two-step bypass and code replay, password spraying, plain text in the database file, secrets in the share zip | **342 checks, 0 findings** (the first run found 1 real weakness, cookie reuse after logout, which was fixed with the server-side session list) |
| `dev/e2e.py`: scenario tests on SQLite and MySQL | 405 / 405 |
| Unit tests (`python -m unittest discover tests`) | 97 / 97 |
| `bandit -r HealthPortfolio -x HealthPortfolio/tests` (code scanner) | 0 high. 32 medium "SQL built from strings" (B608), all reviewed: the inserted names come from fixed lists, values are parameters. 7 low, all intended: demo-only passwords, `random` for demo data, ignoring errors while closing a connection, an empty default argument |
| `pip-audit -r requirements.txt` (known vulnerabilities in packages, OSV database) | No known vulnerabilities (flask 3.1.3, werkzeug 3.1.9, jinja2 3.1.6, cryptography 51.0.1, pypdf 6.21.4, waitress 3.0.2, segno 1.6.6, mysql-connector-python 26.10.0) |

Run them again after every change, and pip-audit at least monthly: new vulnerabilities are found in old versions.

## 5. Known limits (honest list)

- **Some fields stay readable in the database.** Name, date of birth, username, email, numbers (results, dates) and codes stay plain, because the app searches or calculates on them in the database. Anyone with database access sees *who* has an account and their numeric results, but not the text of conditions, medicines, allergies, notes or hospital records.
- **One server, one key.** The data key sits on the same server as the app. Encryption protects copies of the database and backups, not a server that is fully taken over. A key-management service (KMS or HSM) would be the next step.
- **No SMS.** It costs money, so it was left out. Patients without a smartphone rely on backup codes or emailed codes.
- **Single process.** The limits and sessions live in the database, so several processes are fine. The test setup has no load balancer and no web application firewall.
- **Not tested by an outsider.** These tests were written by the same people who wrote the app. An independent penetration test is needed before real patients use the app (see section 6).
- **Share links are bearer links.** Anyone holding the link (and the PIN, if set) can open it until it expires or is ended. The patient
  is told this on the Share page, and every opening is listed.
- **Hindi is partial.** The patient's MediLocker journey and the privacy notice are in Hindi; other pages and the hospital portal are English.
- **Children's ranges.** Results of children are shown without a reference range; paediatric ranges are not built in.
- **Legal review.** The DPDP features follow the Act and Rules as published in November 2025. A lawyer should confirm them, together with ABDM's health data policy and whether MediLocker must register as a consent manager.

## 6. Checklist for an independent tester (before going live)

1. Scope: the hosted test site (patient app, `/hospital` portal), the database, backups and the host settings. The source code is available.
2. Accounts: two patients, one guardian link, two hospitals with an admin, doctor, nurse and desk account each. Use demo data only.
3. Sign-in: brute force, credential stuffing, lockout bypass, two-step bypass, backup-code reuse, emailed-code guessing, password reset with a recovery code, session fixation and cookie theft.
4. Authorisation: every id in every URL and form, for patient against patient, staff against patient, desk against doctor, and hospital against hospital. Break-glass misuse. Admin actions across hospitals.
5. Injection and output: SQL, template and header injection; stored and reflected XSS; PDF upload parsing.
6. MediLocker consent: replaying an approval code, approving after expiry, approving after withdrawal, a guardian acting after the link ended.
7. Crypto and secrets: key handling on the host, backup decryption without the key, TLS settings (aim for an A on SSL Labs), HSTS.
8. Privacy: the full download is complete, deletion really deletes, logs keep no identity after deletion, the retention purge runs.
9. Report: each finding with its severity, how to reproduce it and a fix. Fix and re-test before launch.

## 7. If data is exposed (breach runbook)

1. **Contain**, within the first hour. Take the site offline or block the hole. Rotate `SECRET_KEY` (this logs everyone out), the MySQL password and, if the key may have leaked, the data key (`encrypt_data.py` with a new `DATA_KEY_ID`). Switch off any staff account involved.
2. **Keep evidence.** Make an encrypted backup (`dev/backup_db.py --name incident`), and save the host logs and the `access_log`.
3. **Work out the scope.** Which people, which data, from when to when, and whether the data was encrypted and the key safe.
4. **Tell the Data Protection Board of India within 72 hours** of finding out, as the DPDP Rules 2025 require. Then send a detailed report as the Rules ask.
5. **Tell the affected people without delay**, in plain words: what happened, what data, what we did, what they should do (change their password, turn on two-step sign-in, watch for phishing), and how to reach the grievance officer.
6. **Tell the hospitals** whose staff or patients are affected.
7. **Fix and learn.** Fix the cause, add a test to `dev/attack_suite.py` that would have caught it, and update this file.

Template note to people:
> On [date] we found that [what happened]. It affected [what data] of [whom]. Health text in our database is encrypted; [the key was / was not] exposed.
> We have [what we did]. Please [change your password / turn on two-step sign-in / ...]. Questions: [grievance officer contact].
> You can also complain to the Data Protection Board of India.
