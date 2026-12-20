"""Demo mode: run the app on a SQLite file instead of MySQL.

Used by the free online demo (PythonAnywhere's free plan has no MySQL since January 2026) and by the
developer tests. Real patients belong on MySQL (see the guide, section 4): SQLite here is for a demo with
fictional data. Nothing changes in the app itself: this module swaps db.connect for a SQLite connection
that understands the same %s placeholders.

    import sqlite_demo
    fresh = sqlite_demo.install("/path/to/demo.db")   # before importing app
    from app import app
    if fresh:
        sqlite_demo.seed()                             # the demo users and the demo hospital
"""
import os
import re
import sqlite3
from datetime import date, datetime
from decimal import Decimal

import mysql.connector

import db

HERE = os.path.dirname(os.path.abspath(__file__))
_DBFILE = [None]

sqlite3.register_adapter(Decimal, lambda d: str(d))
sqlite3.register_adapter(date, lambda d: d.isoformat())
sqlite3.register_adapter(datetime, lambda d: d.isoformat(sep=" ", timespec="seconds"))
sqlite3.register_adapter(bool, int)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}")


def conv(v):
    if isinstance(v, str):
        if DATE_RE.match(v):
            return date.fromisoformat(v)
        if DT_RE.match(v):
            return datetime.fromisoformat(v[:19])
    return v


class Cur:
    def __init__(self, conn, dictionary):
        self.c = conn.cursor()
        self.d = dictionary

    def execute(self, sql, args=()):
        sql = sql.replace("%s", "?")
        try:
            self.c.execute(sql, tuple(args))
        except sqlite3.IntegrityError as e:
            raise mysql.connector.IntegrityError(msg=str(e), errno=1062)
        except sqlite3.Error as e:
            raise mysql.connector.Error(msg=f"{e} :: {sql}")
        self.rowcount, self.lastrowid = self.c.rowcount, self.c.lastrowid

    def fetchall(self):
        names = [d[0] for d in self.c.description or []]
        rows = [[conv(v) for v in r] for r in self.c.fetchall()]
        return [dict(zip(names, r)) for r in rows] if self.d else rows

    def close(self):
        self.c.close()


class Conn:
    def __init__(self):
        self.k = sqlite3.connect(_DBFILE[0], timeout=15)
        self.k.execute("PRAGMA foreign_keys = ON")

    def cursor(self, dictionary=False):
        return Cur(self.k, dictionary)

    def commit(self): self.k.commit()
    def rollback(self): self.k.rollback()
    def close(self): self.k.close()


SCHEMA = """
CREATE TABLE users (user_id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL, recovery_hash TEXT, name TEXT NOT NULL, date_of_birth TEXT NOT NULL,
  gender TEXT NOT NULL CHECK (gender IN ('MALE','FEMALE','OTHER')), height_cm NUMERIC, weight_kg NUMERIC,
  activity_level TEXT NOT NULL DEFAULT 'Sedentary', dietary_preference TEXT,
  smoking_status TEXT CHECK (smoking_status IN ('NEVER','FORMER','CURRENT')),
  blood_group TEXT CHECK (blood_group IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
  email TEXT, email_verified INTEGER NOT NULL DEFAULT 0, reminders_enabled INTEGER NOT NULL DEFAULT 0,
  email_link_sent_at TEXT, last_reminder_at TEXT, locker_id TEXT UNIQUE, abha_number TEXT, abha_address TEXT, managed_by INTEGER, handover_hash TEXT, handover_expires TEXT, locker_enabled INTEGER NOT NULL DEFAULT 1, nominee_link_id INTEGER,
  notice_version INTEGER NOT NULL DEFAULT 0, totp_secret TEXT, totp_pending TEXT, totp_last_step INTEGER, backup_hashes TEXT,
  login_code_hash TEXT, login_code_expires TEXT, failed_logins INTEGER NOT NULL DEFAULT 0,
  locked_until TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE test_categories (category_id INTEGER PRIMARY KEY, category_name TEXT NOT NULL UNIQUE);
CREATE TABLE test_types (test_id INTEGER PRIMARY KEY, category_id INTEGER NOT NULL REFERENCES test_categories(category_id),
  test_name TEXT NOT NULL UNIQUE, unit TEXT NOT NULL);
CREATE TABLE reference_ranges (range_id INTEGER PRIMARY KEY AUTOINCREMENT, test_id INTEGER NOT NULL REFERENCES test_types(test_id),
  minimum_value NUMERIC, maximum_value NUMERIC, applicable_gender TEXT NOT NULL DEFAULT 'ALL', age_min INTEGER, age_max INTEGER);
CREATE TABLE health_records (record_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  test_id INTEGER NOT NULL REFERENCES test_types(test_id), "value" NUMERIC NOT NULL, test_date TEXT NOT NULL, remarks TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE (user_id, test_id, test_date));
CREATE TABLE health_alerts (alert_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  test_id INTEGER NOT NULL, record_id INTEGER REFERENCES health_records(record_id) ON DELETE CASCADE,
  alert_type TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  is_resolved INTEGER NOT NULL DEFAULT 0);
CREATE TABLE lifestyle_records (lifestyle_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  record_date TEXT NOT NULL, sleep_hours NUMERIC, exercise_minutes INTEGER, water_liters NUMERIC, steps INTEGER,
  weight_kg NUMERIC, waist_cm NUMERIC, cigarettes INTEGER, alcohol_drinks NUMERIC, notes TEXT,
  UNIQUE (user_id, record_date));
CREATE TABLE guidance (guidance_id INTEGER PRIMARY KEY AUTOINCREMENT, test_id INTEGER NOT NULL, status TEXT NOT NULL,
  food_advice TEXT, lifestyle_advice TEXT, doctor_note TEXT, UNIQUE (test_id, status));
CREATE TABLE conditions (condition_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  name TEXT NOT NULL, diagnosed_on TEXT, is_active INTEGER NOT NULL DEFAULT 1, notes TEXT, icd10_code TEXT, is_sensitive INTEGER NOT NULL DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE allergies (allergy_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  substance TEXT NOT NULL, substance_key TEXT, reaction TEXT, severity TEXT NOT NULL DEFAULT 'MILD' CHECK (severity IN ('MILD','MODERATE','SEVERE')),
  created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE (user_id, substance_key));
CREATE TABLE medications (medication_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  name TEXT NOT NULL, dose TEXT, how_often TEXT, kind TEXT NOT NULL DEFAULT 'MEDICINE' CHECK (kind IN ('MEDICINE','SUPPLEMENT')),
  reason TEXT, dose_times TEXT, is_sensitive INTEGER NOT NULL DEFAULT 0, start_date TEXT, end_date TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE checkups_done (checkup_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  check_key TEXT NOT NULL, done_on TEXT NOT NULL, next_due TEXT, notes TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (user_id, check_key, done_on));
CREATE TABLE hospitals (hospital_id INTEGER PRIMARY KEY AUTOINCREMENT, hospital_code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
  city TEXT, hfr_id TEXT, is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE staff (staff_id INTEGER PRIMARY KEY AUTOINCREMENT, hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
  username TEXT NOT NULL COLLATE NOCASE, name TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('ADMIN','DOCTOR','NURSE','DESK')),
  registration_no TEXT, hpr_id TEXT, password_hash TEXT NOT NULL, must_change_password INTEGER NOT NULL DEFAULT 1, failed_logins INTEGER NOT NULL DEFAULT 0,
  locked_until TEXT, totp_secret TEXT, totp_pending TEXT, totp_last_step INTEGER, backup_hashes TEXT,
  is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE (hospital_id, username));
CREATE TABLE access_requests (request_id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE, hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
  staff_id INTEGER NOT NULL REFERENCES staff(staff_id), purpose TEXT NOT NULL, purpose_note TEXT, scopes TEXT NOT NULL, hours INTEGER NOT NULL,
  kind TEXT NOT NULL DEFAULT 'REQUEST' CHECK (kind IN ('REQUEST','EMERGENCY')),
  status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','DENIED','REVOKED','BLOCKED')),
  code_hash TEXT, code_tries INTEGER NOT NULL DEFAULT 0, decided_by_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
  decided_via TEXT, reason TEXT, confirmed_by_staff_id INTEGER REFERENCES staff(staff_id), created_at TEXT NOT NULL, decided_at TEXT,
  expires_at TEXT, reviewed_at TEXT, review_note TEXT);
CREATE TABLE access_log (log_id INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id INTEGER NOT NULL REFERENCES access_requests(request_id) ON DELETE CASCADE, staff_id INTEGER NOT NULL REFERENCES staff(staff_id),
  patient_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE, hospital_id INTEGER NOT NULL, section TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE lookup_attempts (attempt_id INTEGER PRIMARY KEY AUTOINCREMENT, staff_id INTEGER NOT NULL REFERENCES staff(staff_id),
  at TEXT NOT NULL, found INTEGER NOT NULL);
CREATE TABLE guardian_links (link_id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  guardian_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE, relationship TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','ACTIVE')), created_at TEXT NOT NULL, UNIQUE (patient_id, guardian_user_id));
CREATE TABLE visit_records (visit_id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE, hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
  staff_id INTEGER NOT NULL REFERENCES staff(staff_id), request_id INTEGER REFERENCES access_requests(request_id) ON DELETE SET NULL,
  visit_date TEXT NOT NULL, diagnosis TEXT NOT NULL, icd10_code TEXT, treatment TEXT, notes TEXT, follow_up TEXT, seal TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE reported_history (entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE, hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
  staff_id INTEGER NOT NULL REFERENCES staff(staff_id), request_id INTEGER REFERENCES access_requests(request_id) ON DELETE SET NULL,
  reporter_type TEXT NOT NULL CHECK (reporter_type IN ('PATIENT','GUARDIAN','OTHER')), reporter_name TEXT NOT NULL, relationship TEXT,
  category TEXT NOT NULL, text TEXT NOT NULL, verified_by_staff_id INTEGER REFERENCES staff(staff_id), verified_at TEXT, created_at TEXT NOT NULL);
CREATE TABLE consent_records (consent_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  purpose TEXT NOT NULL CHECK (purpose IN ('ACCOUNT','MEDILOCKER','REMINDERS')), action TEXT NOT NULL CHECK (action IN ('GIVEN','WITHDRAWN')),
  notice_version INTEGER NOT NULL, given_by_user_id INTEGER, at TEXT NOT NULL);
CREATE TABLE grievances (grievance_id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL UNIQUE,
  user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL, category TEXT NOT NULL, text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','ANSWERED')), reply TEXT, created_at TEXT NOT NULL, answered_at TEXT);
CREATE TABLE hospital_terms (acceptance_id INTEGER PRIMARY KEY AUTOINCREMENT, hospital_id INTEGER NOT NULL REFERENCES hospitals(hospital_id),
  staff_id INTEGER NOT NULL REFERENCES staff(staff_id), terms_version INTEGER NOT NULL, accepted_at TEXT NOT NULL);
CREATE TABLE rate_events (event_id INTEGER PRIMARY KEY AUTOINCREMENT, bucket TEXT NOT NULL, ip_hash TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE user_devices (device_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, UNIQUE (user_id, token_hash));
CREATE TABLE access_log_archive (archive_id INTEGER PRIMARY KEY AUTOINCREMENT, subject_hash TEXT NOT NULL, staff_id INTEGER NOT NULL,
  hospital_id INTEGER NOT NULL, section TEXT NOT NULL, at TEXT NOT NULL, archived_at TEXT NOT NULL);
CREATE TABLE user_sessions (sid_hash TEXT PRIMARY KEY, kind TEXT NOT NULL, owner_id INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE share_links (link_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE, label TEXT, scopes TEXT NOT NULL, pin_hash TEXT, pin_tries INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL, revoked_at TEXT);
CREATE TABLE share_views (view_id INTEGER PRIMARY KEY AUTOINCREMENT, link_id INTEGER NOT NULL REFERENCES share_links(link_id) ON DELETE CASCADE,
  at TEXT NOT NULL);
CREATE TABLE documents (document_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  category TEXT NOT NULL, title TEXT NOT NULL, doc_date TEXT, mime TEXT NOT NULL, size_bytes INTEGER NOT NULL, content BLOB NOT NULL,
  is_sensitive INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE dose_log (dose_id INTEGER PRIMARY KEY AUTOINCREMENT, medication_id INTEGER NOT NULL REFERENCES medications(medication_id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE, day TEXT NOT NULL, slot TEXT NOT NULL, taken_at TEXT NOT NULL,
  UNIQUE (medication_id, day, slot));
CREATE TABLE result_reuse (reuse_id INTEGER PRIMARY KEY AUTOINCREMENT, request_id INTEGER NOT NULL REFERENCES access_requests(request_id) ON DELETE CASCADE,
  hospital_id INTEGER NOT NULL, staff_id INTEGER NOT NULL, test_id INTEGER NOT NULL, at TEXT NOT NULL, UNIQUE (request_id, test_id));
"""


def create(dbfile):
    """Make the tables and load the reference data (ranges, guidance) into a new SQLite file."""
    k = sqlite3.connect(dbfile)
    k.executescript(SCHEMA)
    ref = open(os.path.join(HERE, "sql", "02_reference_data.sql"), encoding="utf-8").read()
    ref = "\n".join(line for line in ref.splitlines() if not re.match(r"\s*(USE|SET NAMES|ALTER TABLE)", line))
    ref = ref.replace("INSERT IGNORE", "INSERT OR IGNORE").replace("DROP TEMPORARY TABLE", "DROP TABLE")
    k.executescript(ref)
    k.commit()
    print("ranges", k.execute("select count(*) from reference_ranges").fetchone(),
          "guidance", k.execute("select count(*) from guidance").fetchone())
    k.close()


def install(dbfile):
    """Point the app at a SQLite file (created if missing). Returns True when the file is new."""
    _DBFILE[0] = dbfile
    db.connect = Conn
    fresh = not os.path.exists(dbfile)
    if fresh:
        create(dbfile)
    return fresh


def seed():
    """Add the demo users and the demo hospital (needs the app imported first)."""
    import seed_demo
    seed_demo.main()
