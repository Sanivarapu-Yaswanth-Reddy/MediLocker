# Go-live checklist (before the first real patient)

Tick every line. If one can't be ticked, the pilot waits.

## Safety and law
- [ ] **Independent security test** done on the hosted test site, following `../SECURITY.md` section 6, and every high or medium finding fixed and re-tested.
- [ ] **Legal review** of the privacy notice, consent wording, children's profiles (verifiable parental consent), data retention and the hospital terms,
      against the DPDP Act 2023, the DPDP Rules 2025 and ABDM's health data policy.
- [ ] Whether MediLocker must **register as a consent manager** with the Data Protection Board has been answered.
- [ ] A named **grievance officer** with a real `GRIEVANCE_EMAIL` who checks it every working day.
- [ ] The **breach runbook** (`../SECURITY.md` section 7) has been read by the operator and the clinic admin; phone numbers are written in it.

## Hosting
- [ ] The app runs on a host in India with HTTPS (`SECURE_COOKIES=1`, `BEHIND_PROXY=1`), and `/healthz` says ok.
- [ ] `SECRET_KEY` and `DATA_KEYS` are set as encrypted environment variables, and a **copy of the data key** is kept offline by two people.
- [ ] Daily backups are on; a **restore has been tested** into a separate database.
- [ ] Email works (SMTP set), so approval codes, new-device warnings and grievance emails arrive.
- [ ] `send_reminders.py` and `purge_old_logs.py` run every day.

## Clinic
- [ ] The clinic is added with its real HFR ID (`add_hospital.py ... --hfr IN...`), and its admin accepted the hospital terms.
- [ ] Every staff member has their own account and two-step sign-in, and has read the staff quick guide.
- [ ] The desk has the consent script and printed leaflets (English and Hindi).
- [ ] A paper form for the time-at-registration measure is ready (see the evaluation plan).
