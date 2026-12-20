-- =====================================================================
-- 06_upgrade_medilocker.sql : for a database from version 3.2. Adds MediLocker:
-- the locker number and ABHA columns, and the tables for hospitals, staff,
-- access requests, the access log, guardians and hospital records.
-- Nothing is deleted. Locker numbers are given out by the app the next time
-- each person logs in.
--
-- Run it ONCE. Running it a second time gives "Duplicate column name",
-- which is harmless: it means the columns are already there.
--
-- Run in a terminal:   mysql -u root -p < sql/06_upgrade_medilocker.sql
-- =====================================================================

USE healthcare;

ALTER TABLE users
  ADD COLUMN locker_id   CHAR(12) NULL UNIQUE AFTER last_reminder_at,
  ADD COLUMN abha_number CHAR(14) NULL AFTER locker_id;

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
    password_hash        VARCHAR(255) NOT NULL,
    must_change_password BOOLEAN      NOT NULL DEFAULT TRUE,
    failed_logins        INT          NOT NULL DEFAULT 0,
    locked_until         DATETIME     NULL,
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
    purpose_note          VARCHAR(255) NULL,
    scopes                VARCHAR(100) NOT NULL,          -- e.g. summary,labs
    hours                 INT          NOT NULL,
    kind                  VARCHAR(10)  NOT NULL DEFAULT 'REQUEST',   -- REQUEST / EMERGENCY
    status                VARCHAR(10)  NOT NULL DEFAULT 'PENDING',   -- PENDING / APPROVED / DENIED / REVOKED / BLOCKED
    code_hash             CHAR(64)     NULL,
    code_tries            INT          NOT NULL DEFAULT 0,
    decided_by_user_id    INT          NULL,              -- the patient or a guardian
    decided_via           VARCHAR(12)  NULL,              -- APP / CODE / BREAK_GLASS
    reason                VARCHAR(500) NULL,              -- break-glass reason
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
    diagnosis   VARCHAR(255) NOT NULL,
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
    reporter_name        VARCHAR(100)  NOT NULL,
    relationship         VARCHAR(30)   NULL,
    category             VARCHAR(20)   NOT NULL,
    text                 VARCHAR(1000) NOT NULL,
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

SHOW TABLES;   -- expect 20 tables
