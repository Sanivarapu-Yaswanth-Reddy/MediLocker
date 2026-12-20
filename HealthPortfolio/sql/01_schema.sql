-- =====================================================================
-- 01_schema.sql : every table, for a NEW computer or a fresh database.
--
-- Safe to run more than once: it only creates what is missing and never
-- deletes data. If you already have a database from an earlier version,
-- run the upgrade scripts instead: 03_upgrade_existing.sql (from version 1),
-- 04_upgrade_v3.sql (from version 2), 05_upgrade_v3_2.sql (from version 3)
-- 06_upgrade_medilocker.sql (from version 3.2), 07_upgrade_safe_hosting.sql (from 4.0)
-- 08_upgrade_standards.sql (from 4.1) and 09_upgrade_v5.sql (from 4.2).
--
-- Run in a terminal:   mysql -u root -p < sql/01_schema.sql
-- =====================================================================

CREATE DATABASE IF NOT EXISTS healthcare
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE healthcare;

CREATE TABLE IF NOT EXISTS users (
    user_id            INT AUTO_INCREMENT PRIMARY KEY,
    username           VARCHAR(30)  NOT NULL UNIQUE,      -- case-insensitive: "Demo" = "demo"
    password_hash      VARCHAR(255) NOT NULL,
    recovery_hash      VARCHAR(255) NULL,                 -- hash of the one-time recovery code
    name               VARCHAR(100) NOT NULL,
    date_of_birth      DATE         NOT NULL,
    gender             VARCHAR(20)  NOT NULL,
    height_cm          DECIMAL(5,1) NULL,
    weight_kg          DECIMAL(5,1) NULL,
    activity_level     VARCHAR(20)  NOT NULL DEFAULT 'Sedentary',
    dietary_preference VARCHAR(30)  NULL,                 -- not used yet
    smoking_status     VARCHAR(10)  NULL,                 -- NEVER / FORMER / CURRENT
    blood_group        VARCHAR(3)   NULL,
    email              VARCHAR(254) NULL,                 -- for reminders, once confirmed
    email_verified     BOOLEAN      NOT NULL DEFAULT FALSE,
    reminders_enabled  BOOLEAN      NOT NULL DEFAULT FALSE,
    email_link_sent_at DATETIME     NULL,                 -- last confirmation email (limits resending)
    last_reminder_at   DATETIME     NULL,                 -- at most one reminder a week
    locker_id          CHAR(12)     NULL UNIQUE,          -- MediLocker number (12 digits, Verhoeff check digit)
    abha_number        VARCHAR(160) NULL,                 -- optional ABHA number (encrypted), for linking to ABDM later
    abha_address       VARCHAR(200) NULL,                 -- optional ABHA address like name@abdm (encrypted), version 4.2
    managed_by         INT          NULL,                 -- version 5.0: a child's profile, managed by this parent's user_id
    handover_hash      CHAR(64)     NULL,                 -- one-time code for handing a profile over at 18 (hashed)
    handover_expires   DATETIME     NULL,
    locker_enabled     BOOLEAN      NOT NULL DEFAULT TRUE, -- FALSE = MediLocker consent withdrawn: hospitals can not find the person
    nominee_link_id    INT          NULL,                 -- the guardian link of the nominee (DPDP Act section 14)
    notice_version     INT          NOT NULL DEFAULT 0,   -- the privacy notice version the person last agreed to
    totp_secret        VARCHAR(160) NULL,                 -- two-step sign-in secret (encrypted); NULL = not turned on
    totp_pending       VARCHAR(160) NULL,                 -- secret being set up, until the first code is confirmed
    totp_last_step     BIGINT       NULL,                 -- last 30-second step used: a code works once
    backup_hashes      TEXT         NULL,                 -- keyed hashes of the unused backup codes
    login_code_hash    CHAR(64)     NULL,                 -- emailed sign-in code (hashed) and when it expires
    login_code_expires DATETIME     NULL,
    failed_logins      INT          NOT NULL DEFAULT 0,
    locked_until       DATETIME     NULL,
    created_at         TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_gender   CHECK (gender IN ('MALE', 'FEMALE', 'OTHER')),
    CONSTRAINT chk_activity CHECK (activity_level IN ('Sedentary', 'Light', 'Moderate', 'Active')),
    CONSTRAINT chk_smoking  CHECK (smoking_status IN ('NEVER', 'FORMER', 'CURRENT')),
    CONSTRAINT chk_blood    CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'))
);

CREATE TABLE IF NOT EXISTS test_categories (
    category_id   INT PRIMARY KEY,
    category_name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS test_types (
    test_id     INT PRIMARY KEY,
    category_id INT          NOT NULL,
    test_name   VARCHAR(100) NOT NULL UNIQUE,
    unit        VARCHAR(20)  NOT NULL,
    FOREIGN KEY (category_id) REFERENCES test_categories(category_id)
);

CREATE TABLE IF NOT EXISTS reference_ranges (
    range_id          INT AUTO_INCREMENT PRIMARY KEY,
    test_id           INT           NOT NULL,
    minimum_value     DECIMAL(12,3) NULL,                 -- NULL = no lower limit
    maximum_value     DECIMAL(12,3) NULL,                 -- NULL = no upper limit
    applicable_gender VARCHAR(10)   NOT NULL DEFAULT 'ALL',
    age_min           INT           NOT NULL DEFAULT 18,
    age_max           INT           NOT NULL DEFAULT 120,
    FOREIGN KEY (test_id) REFERENCES test_types(test_id),
    CONSTRAINT chk_range_gender CHECK (applicable_gender IN ('ALL', 'MALE', 'FEMALE')),
    CONSTRAINT chk_range_age    CHECK (age_min <= age_max)
);

CREATE TABLE IF NOT EXISTS health_records (
    record_id  INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT           NOT NULL,
    test_id    INT           NOT NULL,
    `value`    DECIMAL(12,3) NOT NULL,
    test_date  DATE          NOT NULL,
    remarks    TEXT          NULL,                     -- encrypted
    created_at TIMESTAMP     DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (test_id) REFERENCES test_types(test_id),
    UNIQUE KEY uq_user_test_date (user_id, test_id, test_date),   -- one result per test per day
    KEY idx_user_date (user_id, test_date),
    CONSTRAINT chk_value CHECK (`value` >= 0)
);

CREATE TABLE IF NOT EXISTS health_alerts (
    alert_id    INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT          NOT NULL,
    test_id     INT          NOT NULL,
    record_id   INT          NULL,
    alert_type  VARCHAR(20)  NOT NULL,                    -- LOW_VALUE / HIGH_VALUE
    severity    VARCHAR(10)  NOT NULL,                    -- MEDIUM / HIGH
    message     VARCHAR(255) NOT NULL,
    created_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    is_resolved BOOLEAN      NOT NULL DEFAULT FALSE,
    FOREIGN KEY (user_id)   REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (test_id)   REFERENCES test_types(test_id),
    CONSTRAINT fk_alert_record FOREIGN KEY (record_id)
        REFERENCES health_records(record_id) ON DELETE CASCADE,
    KEY idx_user_open (user_id, is_resolved)
);

CREATE TABLE IF NOT EXISTS lifestyle_records (
    lifestyle_id     INT AUTO_INCREMENT PRIMARY KEY,
    user_id          INT          NOT NULL,
    record_date      DATE         NOT NULL,
    sleep_hours      DECIMAL(4,2) NULL,
    exercise_minutes INT          NULL,
    water_liters     DECIMAL(4,1) NULL,
    steps            INT          NULL,
    weight_kg        DECIMAL(5,1) NULL,
    waist_cm         DECIMAL(5,1) NULL,
    cigarettes       INT          NULL,
    alcohol_drinks   DECIMAL(4,1) NULL,                  -- standard drinks
    notes            VARCHAR(255) NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_day (user_id, record_date),       -- one entry per day
    CONSTRAINT chk_sleep    CHECK (sleep_hours BETWEEN 0 AND 24),
    CONSTRAINT chk_exercise CHECK (exercise_minutes BETWEEN 0 AND 1440),
    CONSTRAINT chk_water    CHECK (water_liters BETWEEN 0 AND 20),
    CONSTRAINT chk_steps    CHECK (steps BETWEEN 0 AND 200000),
    CONSTRAINT chk_weight   CHECK (weight_kg BETWEEN 25 AND 350),
    CONSTRAINT chk_waist    CHECK (waist_cm BETWEEN 40 AND 250),
    CONSTRAINT chk_cigs     CHECK (cigarettes BETWEEN 0 AND 200),
    CONSTRAINT chk_alcohol  CHECK (alcohol_drinks BETWEEN 0 AND 50)
);

CREATE TABLE IF NOT EXISTS guidance (
    guidance_id      INT AUTO_INCREMENT PRIMARY KEY,
    test_id          INT          NOT NULL,
    status           VARCHAR(10)  NOT NULL,
    food_advice      TEXT,
    lifestyle_advice TEXT,
    doctor_note      VARCHAR(255),
    FOREIGN KEY (test_id) REFERENCES test_types(test_id),
    UNIQUE (test_id, status),
    CHECK (status IN ('LOW', 'HIGH'))
);

-- ------------------------------------------------- added in version 3: health record and check-ups

CREATE TABLE IF NOT EXISTS conditions (
    condition_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT          NOT NULL,
    name         VARCHAR(600) NOT NULL,                  -- encrypted (the form allows 100 characters)
    diagnosed_on DATE         NULL,
    is_active    BOOLEAN      NOT NULL DEFAULT TRUE,
    notes        TEXT         NULL,                      -- encrypted
    icd10_code   VARCHAR(7)   NULL,                      -- WHO ICD-10 code, e.g. E11 (version 4.2)
    is_sensitive BOOLEAN      NOT NULL DEFAULT FALSE,    -- private: hospitals see it only when the patient says so (5.0)
    created_at   TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_cond_user (user_id)
);

CREATE TABLE IF NOT EXISTS allergies (
    allergy_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT          NOT NULL,
    substance  VARCHAR(600) NOT NULL,                     -- encrypted
    substance_key CHAR(64)  NULL,                         -- keyed fingerprint, so duplicates are still refused
    reaction   TEXT         NULL,                         -- encrypted
    severity   VARCHAR(10)  NOT NULL DEFAULT 'MILD',
    created_at TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_substance_key (user_id, substance_key),
    CONSTRAINT chk_allergy_sev CHECK (severity IN ('MILD', 'MODERATE', 'SEVERE'))
);

CREATE TABLE IF NOT EXISTS medications (
    medication_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT          NOT NULL,
    name          VARCHAR(600) NOT NULL,                  -- encrypted, like dose, how_often and reason
    dose          VARCHAR(400) NULL,                      -- e.g. 5 mg
    how_often     VARCHAR(400) NULL,                      -- e.g. once a day
    kind          VARCHAR(12)  NOT NULL DEFAULT 'MEDICINE',
    reason        VARCHAR(600) NULL,                      -- what it is for
    dose_times    VARCHAR(40)  NULL,                      -- version 5.0: morning,afternoon,evening,night
    is_sensitive  BOOLEAN      NOT NULL DEFAULT FALSE,    -- private (version 5.0)
    start_date    DATE         NULL,
    end_date      DATE         NULL,                      -- NULL = still taking it
    created_at    TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_med_user (user_id),
    CONSTRAINT chk_med_kind  CHECK (kind IN ('MEDICINE', 'SUPPLEMENT')),
    CONSTRAINT chk_med_dates CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);

CREATE TABLE IF NOT EXISTS checkups_done (
    checkup_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT          NOT NULL,
    check_key  VARCHAR(30)  NOT NULL,                     -- e.g. dental, eyes (see CHECKS in logic.py)
    done_on    DATE         NOT NULL,
    next_due   DATE         NULL,                         -- when the doctor said to come back
    notes      TEXT         NULL,                         -- encrypted
    created_at TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_check_day (user_id, check_key, done_on)
);

-- ------------------------------------------------- added in version 4: MediLocker

CREATE TABLE IF NOT EXISTS hospitals (
    hospital_id   INT AUTO_INCREMENT PRIMARY KEY,
    hospital_code VARCHAR(12)  NOT NULL UNIQUE,           -- issued by the operator (add_hospital.py)
    name          VARCHAR(120) NOT NULL,
    city          VARCHAR(80)  NULL,
    hfr_id        VARCHAR(20)  NULL,                      -- the national facility registry ID, later
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP    DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS staff (
    staff_id             INT AUTO_INCREMENT PRIMARY KEY,
    hospital_id          INT          NOT NULL,
    username             VARCHAR(30)  NOT NULL,
    name                 VARCHAR(100) NOT NULL,
    role                 VARCHAR(10)  NOT NULL,
    registration_no      VARCHAR(40)  NULL,               -- medical council registration, for doctors
    hpr_id               VARCHAR(40)  NULL,               -- Healthcare Professionals Registry ID (ABDM), version 4.2
    password_hash        VARCHAR(255) NOT NULL,
    must_change_password BOOLEAN      NOT NULL DEFAULT TRUE,
    failed_logins        INT          NOT NULL DEFAULT 0,
    locked_until         DATETIME     NULL,
    totp_secret          VARCHAR(160) NULL,               -- two-step sign-in (required for staff), encrypted
    totp_pending         VARCHAR(160) NULL,
    totp_last_step       BIGINT       NULL,
    backup_hashes        TEXT         NULL,
    is_active            BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id),
    UNIQUE KEY uq_hospital_username (hospital_id, username),
    CONSTRAINT chk_staff_role CHECK (role IN ('ADMIN', 'DOCTOR', 'NURSE', 'DESK'))
);

CREATE TABLE IF NOT EXISTS access_requests (
    request_id            INT AUTO_INCREMENT PRIMARY KEY,
    patient_id            INT          NOT NULL,
    hospital_id           INT          NOT NULL,
    staff_id              INT          NOT NULL,          -- who asked (or started break-glass)
    purpose               VARCHAR(20)  NOT NULL,
    purpose_note          TEXT         NULL,              -- encrypted
    scopes                VARCHAR(100) NOT NULL,          -- e.g. summary,labs
    hours                 INT          NOT NULL,
    kind                  VARCHAR(10)  NOT NULL DEFAULT 'REQUEST',   -- REQUEST / EMERGENCY
    status                VARCHAR(10)  NOT NULL DEFAULT 'PENDING',   -- PENDING / APPROVED / DENIED / REVOKED / BLOCKED
    code_hash             CHAR(64)     NULL,
    code_tries            INT          NOT NULL DEFAULT 0,
    decided_by_user_id    INT          NULL,              -- the patient or a guardian
    decided_via           VARCHAR(12)  NULL,              -- APP / CODE / BREAK_GLASS
    reason                TEXT         NULL,              -- break-glass reason (encrypted)
    confirmed_by_staff_id INT          NULL,              -- break-glass second person
    created_at            DATETIME     NOT NULL,
    decided_at            DATETIME     NULL,
    expires_at            DATETIME     NULL,
    reviewed_at           DATETIME     NULL,              -- break-glass review by the hospital admin
    review_note           VARCHAR(255) NULL,
    FOREIGN KEY (patient_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id),
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id),
    FOREIGN KEY (decided_by_user_id) REFERENCES users(user_id) ON DELETE SET NULL,
    FOREIGN KEY (confirmed_by_staff_id) REFERENCES staff(staff_id),
    KEY idx_req_patient (patient_id, status),
    KEY idx_req_hospital (hospital_id, status),
    CONSTRAINT chk_req_kind CHECK (kind IN ('REQUEST', 'EMERGENCY')),
    CONSTRAINT chk_req_status CHECK (status IN ('PENDING', 'APPROVED', 'DENIED', 'REVOKED', 'BLOCKED'))
);

CREATE TABLE IF NOT EXISTS access_log (                 -- append-only: the app never edits or deletes a row
    log_id      INT AUTO_INCREMENT PRIMARY KEY,
    request_id  INT         NOT NULL,
    staff_id    INT         NOT NULL,
    patient_id  INT         NOT NULL,
    hospital_id INT         NOT NULL,
    section     VARCHAR(20) NOT NULL,                     -- summary, labs, ... or write:visit, write:history
    at          DATETIME    NOT NULL,
    FOREIGN KEY (request_id) REFERENCES access_requests(request_id) ON DELETE CASCADE,
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id),
    FOREIGN KEY (patient_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_log_patient (patient_id, at)
);

CREATE TABLE IF NOT EXISTS lookup_attempts (
    attempt_id INT AUTO_INCREMENT PRIMARY KEY,
    staff_id   INT      NOT NULL,
    at         DATETIME NOT NULL,
    found      BOOLEAN  NOT NULL,
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id),
    KEY idx_lookup_staff (staff_id, at)
);

CREATE TABLE IF NOT EXISTS guardian_links (
    link_id          INT AUTO_INCREMENT PRIMARY KEY,
    patient_id       INT         NOT NULL,
    guardian_user_id INT         NOT NULL,
    relationship     VARCHAR(30) NOT NULL,
    status           VARCHAR(10) NOT NULL DEFAULT 'PENDING',   -- PENDING until the guardian accepts
    created_at       DATETIME    NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (guardian_user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_guardian (patient_id, guardian_user_id),
    CONSTRAINT chk_link_status CHECK (status IN ('PENDING', 'ACTIVE'))
);

CREATE TABLE IF NOT EXISTS visit_records (
    visit_id    INT AUTO_INCREMENT PRIMARY KEY,
    patient_id  INT          NOT NULL,
    hospital_id INT          NOT NULL,
    staff_id    INT          NOT NULL,
    request_id  INT          NULL,
    visit_date  DATE         NOT NULL,
    diagnosis   TEXT         NOT NULL,                    -- encrypted, like treatment and notes
    icd10_code  VARCHAR(7)   NULL,                        -- WHO ICD-10 code of the diagnosis (version 4.2)
    treatment   TEXT         NULL,
    notes       TEXT         NULL,
    follow_up   DATE         NULL,
    seal        CHAR(64)     NOT NULL,                    -- HMAC of the fields: shows later changes
    created_at  DATETIME     NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id),
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id),
    FOREIGN KEY (request_id) REFERENCES access_requests(request_id) ON DELETE SET NULL,
    KEY idx_visit_patient (patient_id, visit_date)
);

CREATE TABLE IF NOT EXISTS reported_history (
    entry_id             INT AUTO_INCREMENT PRIMARY KEY,
    patient_id           INT           NOT NULL,
    hospital_id          INT           NOT NULL,
    staff_id             INT           NOT NULL,          -- who wrote it down
    request_id           INT           NULL,
    reporter_type        VARCHAR(10)   NOT NULL,          -- PATIENT / GUARDIAN / OTHER
    reporter_name        VARCHAR(600)  NOT NULL,          -- encrypted
    relationship         VARCHAR(30)   NULL,
    category             VARCHAR(20)   NOT NULL,
    text                 TEXT          NOT NULL,          -- encrypted
    verified_by_staff_id INT           NULL,              -- a doctor confirmed it
    verified_at          DATETIME      NULL,
    created_at           DATETIME      NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id),
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id),
    FOREIGN KEY (request_id) REFERENCES access_requests(request_id) ON DELETE SET NULL,
    FOREIGN KEY (verified_by_staff_id) REFERENCES staff(staff_id),
    KEY idx_hist_patient (patient_id, created_at),
    CONSTRAINT chk_reporter CHECK (reporter_type IN ('PATIENT', 'GUARDIAN', 'OTHER'))
);

-- ------------------------------------------------- added in version 4.1: safe to host

CREATE TABLE IF NOT EXISTS consent_records (            -- append-only: every consent given or withdrawn
    consent_id     INT AUTO_INCREMENT PRIMARY KEY,
    user_id        INT         NOT NULL,
    purpose        VARCHAR(12) NOT NULL,                  -- ACCOUNT / MEDILOCKER / REMINDERS
    action         VARCHAR(10) NOT NULL,                  -- GIVEN / WITHDRAWN
    notice_version INT         NOT NULL,                  -- which privacy notice the person saw
    given_by_user_id INT       NULL,                      -- a parent consenting for a child (version 5.0)
    at             DATETIME    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_consent_user (user_id, purpose, at),
    CONSTRAINT chk_consent_purpose CHECK (purpose IN ('ACCOUNT', 'MEDILOCKER', 'REMINDERS')),
    CONSTRAINT chk_consent_action CHECK (action IN ('GIVEN', 'WITHDRAWN'))
);

CREATE TABLE IF NOT EXISTS grievances (
    grievance_id INT AUTO_INCREMENT PRIMARY KEY,
    ref          CHAR(10)    NOT NULL UNIQUE,             -- the reference number the person is given
    user_id      INT         NULL,
    category     VARCHAR(20) NOT NULL,
    text         TEXT        NOT NULL,                    -- encrypted
    status       VARCHAR(10) NOT NULL DEFAULT 'OPEN',     -- OPEN / ANSWERED
    reply        TEXT        NULL,                        -- encrypted
    created_at   DATETIME    NOT NULL,
    answered_at  DATETIME    NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL,
    CONSTRAINT chk_grievance_status CHECK (status IN ('OPEN', 'ANSWERED'))
);

CREATE TABLE IF NOT EXISTS hospital_terms (             -- which version of the hospital terms an admin accepted
    acceptance_id INT AUTO_INCREMENT PRIMARY KEY,
    hospital_id   INT      NOT NULL,
    staff_id      INT      NOT NULL,
    terms_version INT      NOT NULL,
    accepted_at   DATETIME NOT NULL,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id),
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id),
    KEY idx_terms_hospital (hospital_id, terms_version)
);

CREATE TABLE IF NOT EXISTS rate_events (                -- per-address limits on sign-in and forms
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    bucket   VARCHAR(20) NOT NULL,                        -- login, register, forgot, code, grievance, staff_login
    ip_hash  CHAR(64)    NOT NULL,                        -- keyed hash: the address itself is not stored
    at       DATETIME    NOT NULL,
    KEY idx_rate (bucket, ip_hash, at)
);

CREATE TABLE IF NOT EXISTS user_devices (               -- browsers a person has signed in from (new-device emails)
    device_id  INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT      NOT NULL,
    token_hash CHAR(64) NOT NULL,
    first_seen DATETIME NOT NULL,
    last_seen  DATETIME NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_device (user_id, token_hash)
);

CREATE TABLE IF NOT EXISTS access_log_archive (         -- access log of deleted accounts, kept 1 year without identity
    archive_id   INT AUTO_INCREMENT PRIMARY KEY,
    subject_hash CHAR(64)    NOT NULL,                    -- keyed hash of the deleted account, not the account
    staff_id     INT         NOT NULL,
    hospital_id  INT         NOT NULL,
    section      VARCHAR(20) NOT NULL,
    at           DATETIME    NOT NULL,
    archived_at  DATETIME    NOT NULL,
    KEY idx_archive_at (at)
);

CREATE TABLE IF NOT EXISTS user_sessions (              -- signed-in browsers; logging out deletes the row, so a copied
    sid_hash   CHAR(64)   NOT NULL PRIMARY KEY,         -- session cookie stops working (only a hash of the id is kept)
    kind       VARCHAR(5) NOT NULL,                     -- user / staff
    owner_id   INT        NOT NULL,
    created_at DATETIME   NOT NULL,
    KEY idx_session_owner (kind, owner_id)
);

-- ------------------------------------------------- added in version 5.0

CREATE TABLE IF NOT EXISTS share_links (                -- read-only links for a doctor or carer
    link_id    INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT          NOT NULL,
    token_hash CHAR(64)     NOT NULL UNIQUE,            -- only a hash of the link is kept
    label      VARCHAR(600) NULL,                       -- who it is for (encrypted)
    scopes     VARCHAR(100) NOT NULL,
    pin_hash   CHAR(64)     NULL,                       -- optional PIN, told separately
    pin_tries  INT          NOT NULL DEFAULT 0,
    created_at DATETIME     NOT NULL,
    expires_at DATETIME     NOT NULL,
    revoked_at DATETIME     NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS share_views (
    view_id INT AUTO_INCREMENT PRIMARY KEY,
    link_id INT      NOT NULL,
    at      DATETIME NOT NULL,
    FOREIGN KEY (link_id) REFERENCES share_links(link_id) ON DELETE CASCADE,
    KEY idx_share_view (link_id, at)
);

CREATE TABLE IF NOT EXISTS documents (                  -- the document vault: files stored encrypted
    document_id  INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT          NOT NULL,
    category     VARCHAR(20)  NOT NULL,                 -- prescription, discharge, lab, imaging, vaccination, other
    title        VARCHAR(600) NOT NULL,                 -- encrypted
    doc_date     DATE         NULL,
    mime         VARCHAR(40)  NOT NULL,                 -- application/pdf, image/jpeg, image/png (checked from the content)
    size_bytes   INT          NOT NULL,
    content      MEDIUMBLOB   NOT NULL,                 -- encrypted file (AES-256-GCM)
    is_sensitive BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at   DATETIME     NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_doc_user (user_id, doc_date)
);

CREATE TABLE IF NOT EXISTS dose_log (                   -- medicine doses ticked as taken
    dose_id       INT AUTO_INCREMENT PRIMARY KEY,
    medication_id INT         NOT NULL,
    user_id       INT         NOT NULL,
    day           DATE        NOT NULL,
    slot          VARCHAR(10) NOT NULL,                 -- morning, afternoon, evening, night
    taken_at      DATETIME    NOT NULL,
    FOREIGN KEY (medication_id) REFERENCES medications(medication_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_dose (medication_id, day, slot)
);

CREATE TABLE IF NOT EXISTS result_reuse (               -- pilot measure: a hospital used a result instead of repeating the test
    reuse_id    INT AUTO_INCREMENT PRIMARY KEY,
    request_id  INT      NOT NULL,
    hospital_id INT      NOT NULL,
    staff_id    INT      NOT NULL,
    test_id     INT      NOT NULL,
    at          DATETIME NOT NULL,
    FOREIGN KEY (request_id) REFERENCES access_requests(request_id) ON DELETE CASCADE,
    UNIQUE KEY uq_reuse (request_id, test_id)
);

SHOW TABLES;   -- expect 32 tables
