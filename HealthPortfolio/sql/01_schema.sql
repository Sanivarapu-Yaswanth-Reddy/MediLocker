-- =====================================================================
-- 01_schema.sql : every table, for a NEW computer or a fresh database.
--
-- Safe to run more than once: it only creates what is missing and never
-- deletes data. If you already have a database from an earlier version,
-- run 03_upgrade_v6.sql instead (from version 5).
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
    managed_by         INT          NULL,                 -- version 5.0: a child's profile, managed by this parent's user_id
    handover_hash      CHAR(64)     NULL,                 -- one-time code for handing a profile over at 18 (hashed)
    handover_expires   DATETIME     NULL,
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
    start_date    DATE         NULL,
    end_date      DATE         NULL,                      -- NULL = still taking it
    created_at    TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_med_user (user_id),
    CONSTRAINT chk_med_kind  CHECK (kind IN ('MEDICINE', 'SUPPLEMENT')),
    CONSTRAINT chk_med_dates CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);

CREATE TABLE IF NOT EXISTS family_links (             -- version 6.1: two accounts that see each other's record
    link_id       INT AUTO_INCREMENT PRIMARY KEY,
    from_user     INT          NOT NULL,                  -- who sent the request
    to_user       INT          NOT NULL,                  -- who has to accept it
    from_relation VARCHAR(20)  NOT NULL,                  -- what the sender says the other person is to them, e.g. Mother
    to_relation   VARCHAR(20)  NULL,                      -- what the other person says the sender is, chosen on accepting
    status        VARCHAR(10)  NOT NULL DEFAULT 'PENDING',-- PENDING or ACCEPTED (a declined request is deleted)
    created_at    DATETIME     NOT NULL,
    accepted_at   DATETIME     NULL,
    FOREIGN KEY (from_user) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (to_user)   REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_family_pair (from_user, to_user),
    KEY idx_family_to (to_user, status)
);

CREATE TABLE IF NOT EXISTS doctor_visits (            -- version 6: visits the person adds on the Check-ups page
    visit_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT          NOT NULL,
    visit_date DATE         NOT NULL,                     -- a future date is a planned visit
    doctor     VARCHAR(600) NOT NULL,                     -- encrypted, like reason and notes
    reason     VARCHAR(600) NULL,
    notes      TEXT         NULL,
    next_visit DATE         NULL,                         -- when the doctor said to come back
    created_at TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_visit_user (user_id, visit_date)
);

-- ------------------------------------------------- added in version 4.1: safe to host

CREATE TABLE IF NOT EXISTS consent_records (            -- append-only: every consent given or withdrawn
    consent_id     INT AUTO_INCREMENT PRIMARY KEY,
    user_id        INT         NOT NULL,
    purpose        VARCHAR(12) NOT NULL,                  -- ACCOUNT / REMINDERS
    action         VARCHAR(10) NOT NULL,                  -- GIVEN / WITHDRAWN
    notice_version INT         NOT NULL,                  -- which privacy notice the person saw
    given_by_user_id INT       NULL,                      -- a parent consenting for a child (version 5.0)
    at             DATETIME    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_consent_user (user_id, purpose, at),
    CONSTRAINT chk_consent_purpose CHECK (purpose IN ('ACCOUNT', 'REMINDERS')),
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

CREATE TABLE IF NOT EXISTS rate_events (                -- per-address limits on sign-in and forms
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    bucket   VARCHAR(20) NOT NULL,                        -- login, register, forgot, code, grievance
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

CREATE TABLE IF NOT EXISTS user_sessions (              -- signed-in browsers; logging out deletes the row, so a copied
    sid_hash   CHAR(64)   NOT NULL PRIMARY KEY,         -- session cookie stops working (only a hash of the id is kept)
    kind       VARCHAR(5) NOT NULL,                     -- always user
    owner_id   INT        NOT NULL,
    created_at DATETIME   NOT NULL,
    KEY idx_session_owner (kind, owner_id)
);

-- ------------------------------------------------- added in version 5.0

CREATE TABLE IF NOT EXISTS share_links (                -- links to a doctor's report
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
    created_at   DATETIME     NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_doc_user (user_id, doc_date)
);

SHOW TABLES;   -- expect 20 tables
