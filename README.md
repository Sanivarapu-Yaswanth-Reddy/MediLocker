# Health Portfolio: A Personal Health Record for Families and Doctors

A Class XII Computer Science investigatory project (CBSE, 2026-27) by **S. Yaswanth Reddy** and
**V. Chandrahas Varma**, Class XII - B, Delhi Public School, Nacharam, Secunderabad.

Health Portfolio replaces the folder of lab reports and prescriptions that most families keep at home. It stores
results, medicines, allergies, doctor visits and documents in one place, explains what the numbers mean, and lets
family members and doctors see the record only when the person agrees.

**Live demo:** https://yaswanthreddysanivarapu.pythonanywhere.com (fictional data only; please don't enter real
health information). The demo site may be a version behind the code here.

## Documents

- [Project report with the complete source code (PDF)](Health_Portfolio_Project.pdf)
- [Source code on its own (PDF)](Health_Portfolio_Source_Code.pdf)

## Main features

- Lab results checked against the right range for the person's age and gender, with alerts, trends and advice
- Reading a lab report straight from a PDF
- Conditions, allergies, medicines and an encrypted place for documents
- Check-ups in two parts: doctor visits you add, and check-ups suggested only when a test has stayed outside its
  optimal range
- Linked family accounts: one person sends a request and says how they are related, the other accepts, and both can
  then see each other's record, read-only
- Children's profiles kept by a parent and handed over at 18
- One link that opens a structured doctor's report; it expires, can need a PIN and records every opening
- Encryption of sensitive data, two-step sign-in, and privacy pages based on India's DPDP Act
- Health data standards: LOINC test codes, ICD-10 diagnoses and FHIR R4 export
- Works on phones and computers, in light and dark mode

## Languages and tools

| Language | Used for |
|---|---|
| Python (Flask) | The program: pages, rules, security |
| SQL (MySQL) | The database: 21 tables, the 48 tests and their ranges |
| HTML (Jinja) | The layout of every page |
| CSS | The look: colours, layout, light and dark mode |
| JavaScript | Quicker forms and the installable phone app |

## Project layout

```
HealthPortfolio/   the app (app.py is the entry point)
  sql/             database scripts
  templates/       HTML pages
  static/          CSS, JavaScript and icons
  tests/           unit tests
dev/               test suites and the scripts that build the report
```

## Run it on your computer (no MySQL needed)

```
pip install -r HealthPortfolio/requirements.txt
```

1. Copy `dev/config_template.py` to `HealthPortfolio/config.py`.
2. Run `python HealthPortfolio/encrypt_data.py --new-key` and paste the key it prints into `DATA_KEYS` in `config.py`.
3. Start the app:

```
python dev/run_sqlite.py HealthPortfolio demo.db serve
```

Open http://localhost:5001. A new SQLite file is created with fictional demo users, and their logins are printed in
the terminal.

To run it with MySQL instead, fill in your own password and keys in `config.py`, run `sql/01_schema.sql` and
`sql/02_reference_data.sql`, and start `python HealthPortfolio/app.py`. If you have a version 5 database, make a backup
and run `sql/03_upgrade_v6.sql`; it deletes the old hospital tables. `config.py` is never uploaded.

## Tests

- `cd HealthPortfolio; python -m unittest discover -s tests; cd ..`: 96 unit tests
- `python dev/e2e.py`: 405 scenario checks
- `python dev/attack_suite.py`: 209 security checks

## About the name

An earlier version was called MediLocker and had a hospital side. It was removed in version 6 to keep the app simple;
the report explains why. This repository kept its address.

This is a school project. It gives general health information, not medical advice.
