# Health Portfolio App

A web app to keep your lab results (blood tests, vitamins, cholesterol, blood pressure…) in one place.
It shows which values are low, in range or high for your age and gender, draws charts over time,
raises alerts, gives general guidance, tracks sleep / exercise / water / steps / weight, keeps your
allergies, conditions and medicines, plans your check-ups and screenings, estimates your 10-year heart
risk, reads the values out of a lab report PDF for you to check, prints a one-page report for a doctor, and includes
**MediLocker**: hospitals open your record only with your (or a guardian's) approval, and every look is logged.
Health text is stored encrypted, sign-in can use an authenticator app, and the privacy features follow India's DPDP Act.
It also speaks the health data standards: LOINC test codes, WHO ICD-10 diagnoses and FHIR R4 files (download and import), ready for India's ABDM.
Version 5.0 adds family profiles and children's lockers, private records, share links for a doctor or carer, an encrypted document vault,
phone health app import, a medicine chart, anonymised statistics, a pilot kit (`HealthPortfolio/pilot/`) and Hindi (हिन्दी).

> Test codes contain content from LOINC (https://loinc.org), © Regenstrief Institute, Inc. and the LOINC Committee, free under the LOINC licence. Built with Python (Flask), MySQL, HTML, CSS and a little JavaScript.

> General information only, based on typical reference ranges. Not a diagnosis or medical advice.

## What is in this folder

| Item | What it is |
|---|---|
| `HealthPortfolio/` | The app itself (this is the folder you run it from) |
| `Health_Portfolio_Project.md` | The full guide: how everything works, every file explained, testing, edge cases, troubleshooting |
| `README.md` | This page: how to get it running |

## Run it on your computer (about 10 minutes)

You need **Python 3.10 or newer** and **MySQL 8** (MySQL Community Server; remember the root password you choose while installing it).

**1. Install the Python packages.** Open a terminal in the `HealthPortfolio` folder:

```
pip install -r requirements.txt
```

**2. Put your MySQL password in `HealthPortfolio/config.py`.** Open it in any text editor and type it between the quotes:

```python
DB_PASSWORD = os.environ.get("DB_PASSWORD", "your-mysql-password")
```

**2b. Make a data key** (version 4.1 encrypts health text in the database). Still in the `HealthPortfolio` folder:

```
python encrypt_data.py --new-key
```

Paste the printed key between the empty quotes of `DATA_KEYS` in `config.py`. **Keep a copy of the key somewhere safe**:
without it the encrypted data can't be read again.

**3. Create the database.** Still in the `HealthPortfolio` folder. It asks for your MySQL password each time.

Windows (PowerShell):

```
cmd /c "mysql -u root -p --default-character-set=utf8mb4 < sql\01_schema.sql"
cmd /c "mysql -u root -p --default-character-set=utf8mb4 < sql\02_reference_data.sql"
```

Mac / Linux:

```
mysql -u root -p --default-character-set=utf8mb4 < sql/01_schema.sql
mysql -u root -p --default-character-set=utf8mb4 < sql/02_reference_data.sql
```

If the terminal says `mysql` is not recognised, use its full path, for example
`"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"` on Windows.

**4. (Optional) Add two demo users** with a year of made-up results:

```
python seed_demo.py
```

**5. Start the app:**

```
python app.py
```

Open **http://127.0.0.1:5000** in your browser. Log in with a demo user, or press **Create one** to make your own account.

| Demo username | Password | What you will see |
|---|---|---|
| `demo_ravi` | `Demo1234` | High cholesterol, glucose and blood pressure: alerts, guidance, charts |
| `demo_asha` | `Demo1234` | Mostly in-range results |

Stop the app with **Ctrl + C** in the terminal.

## Things to try

- **Results → + Add a full lab report:** type a whole lab report at once. Try `5,4` (refused: use a dot) or HDL `1.1` (looks like the wrong unit, so it asks before saving).
- **History:** pick a test to see its chart against the reference range.
- **Alerts** and **Guidance** for out-of-range results; **Doctor report** for a printable summary.
- **Forgot password?** on the log-in page, using the recovery code you get when you register.

## If something goes wrong

- **"Database problem" page:** MySQL is not running, or the password in `config.py` is wrong.
- **`No module named flask`:** run step 1 again, with the same Python you use for `python app.py`.
- **Special characters look like `Âµ`:** run step 3 again with `--default-character-set=utf8mb4` (it is safe to repeat).
- More answers are in `Health_Portfolio_Project.md`, section 11 "Troubleshooting".

## Before putting it on the internet

Set `SECRET_KEY` in `config.py` to a long random value
(`python -c "import secrets; print(secrets.token_hex(32))"`), turn debug off (`FLASK_DEBUG=0`),
use HTTPS with `SECURE_COOKIES=1`, and give MySQL a strong password. Read `HealthPortfolio/SECURITY.md` (what is protected,
test results, limits, and a checklist for an independent security test) and section 4.6 of the guide.

## Put it online

The app is ready for a real server (waitress, https, a health check at `/healthz`, weekly email reminders).
Section **4.6 Put it online** of `Health_Portfolio_Project.md` walks through it step by step.

## MediLocker demo

After `python seed_demo.py`, hospital staff log in at `/hospital/login` with Hospital Code `DEMOCITY` and
`demo_admin`, `demo_doctor`, `demo_nurse` or `demo_desk` (password `Demo1234`). Staff also type a sign-in code: add the
demo secret printed by `seed_demo.py` to an authenticator app (Google Authenticator, Aegis, FreeOTP...). To add a real hospital:
`python add_hospital.py "Hospital name" City admin_username "Admin name"`.
