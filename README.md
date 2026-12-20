# MediLocker: A Personal Health Record and Medical Locker

A Class XII Computer Science investigatory project (CBSE, 2026-27) by **S. Yaswanth Reddy** and
**V. Chandrahas Varma**, Class XII - B, Delhi Public School, Nacharam, Secunderabad.

MediLocker keeps a person's whole health history in one safe place and lets doctors and hospitals see it
**only with the person's approval**. It explains lab results in plain words, shows trends, plans check-ups,
and gives every person a 12-digit MediLocker number that a hospital can use to ask for access to chosen parts
of the record for a limited time.

**Source code:** https://github.com/Sanivarapu-Yaswanth-Reddy/MediLocker

**Live demo:** https://yaswanthreddysanivarapu.pythonanywhere.com (fictional data only; please don't enter real
health information).

## Documents

- [Project report (PDF)](MediLocker_Investigatory_Project.pdf)
- [Source code listing (PDF)](MediLocker_Source_Code.pdf)

## Main features

- Lab results checked against the right range for the person's age and gender, with alerts, trends and advice
- Reading a lab report straight from a PDF
- Conditions, allergies, medicines, a medicine chart and a personal check-up plan with a heart risk score
- MediLocker number and QR card; hospital access only after the patient approves, for chosen sections and hours
- Emergency (break-glass) access to the emergency summary only, with a reason, a second staff member and a review
- Family profiles, guardians, time-limited share links and an encrypted document vault
- Encryption of sensitive data, two-step sign-in, and privacy rules following India's DPDP Act
- Health data standards: LOINC test codes, ICD-10 diagnoses, FHIR R4 export and ABHA numbers
- Works on phones and computers, in light and dark mode, with key pages in Hindi

## Languages and tools

| Language | Used for |
|---|---|
| Python (Flask) | The program: pages, rules, security |
| SQL (MySQL) | The database: 32 tables, the 48 tests and their ranges |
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
  pilot/           the clinic pilot kit
dev/               test suites and the scripts that build the report
```

## Run it on your computer (no MySQL needed)

```
pip install -r HealthPortfolio/requirements.txt
python dev/run_sqlite.py HealthPortfolio demo.db serve
```

Then open http://localhost:5001. A new SQLite file is created with fictional demo users.

To run it with MySQL, copy `dev/config_template.py` to `HealthPortfolio/config.py`, fill in your own MySQL
password and keys, run the scripts in `HealthPortfolio/sql/`, and start `python HealthPortfolio/app.py`.
`config.py` is never uploaded.

## Tests

- `cd HealthPortfolio; python -m unittest discover -s tests; cd ..`: unit tests
- `python dev/e2e.py`: scenario checks
- `python dev/attack_suite.py`: security checks

This is a school project. It gives general health information, not medical advice.
