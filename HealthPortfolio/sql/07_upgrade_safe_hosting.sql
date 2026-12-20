-- =====================================================================
-- 07_upgrade_safe_hosting.sql : for a database from version 4.0 (MediLocker phase 1).
-- Version 4.1 makes the app safe to host: encryption at rest, two-step sign-in,
-- privacy notice and consent records, grievances, rate limits and new-device emails.
--
-- It widens the columns that now hold encrypted text and adds the new columns and
-- tables. Nothing is deleted. AFTER running it, encrypt the existing text with:
--     python encrypt_data.py            (then  python encrypt_data.py --check  shows 0)
--
-- MAKE A BACKUP FIRST (python ../dev/backup_db.py). Run it ONCE: a second run stops
-- at "Duplicate column name", which is harmless.
--
-- Run in a terminal:   mysql -u root -p < sql/07_upgrade_safe_hosting.sql
-- =====================================================================

USE healthcare;

ALTER TABLE users
  MODIFY COLUMN abha_number VARCHAR(160) NULL,
  ADD COLUMN locker_enabled     BOOLEAN      NOT NULL DEFAULT TRUE AFTER abha_number,
  ADD COLUMN nominee_link_id    INT          NULL AFTER locker_enabled,
  ADD COLUMN notice_version     INT          NOT NULL DEFAULT 0 AFTER nominee_link_id,
  ADD COLUMN totp_secret        VARCHAR(160) NULL AFTER notice_version,
  ADD COLUMN totp_pending       VARCHAR(160) NULL AFTER totp_secret,
  ADD COLUMN totp_last_step     BIGINT       NULL AFTER totp_pending,
  ADD COLUMN backup_hashes      TEXT         NULL AFTER totp_last_step,
  ADD COLUMN login_code_hash    CHAR(64)     NULL AFTER backup_hashes,
  ADD COLUMN login_code_expires DATETIME     NULL AFTER login_code_hash;

ALTER TABLE staff
  ADD COLUMN totp_secret    VARCHAR(160) NULL AFTER locked_until,
  ADD COLUMN totp_pending   VARCHAR(160) NULL AFTER totp_secret,
  ADD COLUMN totp_last_step BIGINT       NULL AFTER totp_pending,
  ADD COLUMN backup_hashes  TEXT         NULL AFTER totp_last_step;

-- encrypted text is longer than the plain text it hides
ALTER TABLE health_records   MODIFY COLUMN remarks TEXT NULL;
ALTER TABLE conditions       MODIFY COLUMN name VARCHAR(600) NOT NULL, MODIFY COLUMN notes TEXT NULL;
ALTER TABLE medications      MODIFY COLUMN name VARCHAR(600) NOT NULL, MODIFY COLUMN dose VARCHAR(400) NULL,
                             MODIFY COLUMN how_often VARCHAR(400) NULL, MODIFY COLUMN reason VARCHAR(600) NULL;
ALTER TABLE checkups_done    MODIFY COLUMN notes TEXT NULL;
ALTER TABLE access_requests  MODIFY COLUMN purpose_note TEXT NULL, MODIFY COLUMN reason TEXT NULL;
ALTER TABLE visit_records    MODIFY COLUMN diagnosis TEXT NOT NULL;
ALTER TABLE reported_history MODIFY COLUMN reporter_name VARCHAR(600) NOT NULL, MODIFY COLUMN text TEXT NOT NULL;

-- allergies: the database can not compare encrypted names, so duplicates are refused by a keyed
-- fingerprint instead (filled in by encrypt_data.py). The new key is added before the old one is
-- dropped, because the user_id foreign key needs an index at all times.
ALTER TABLE allergies
  ADD COLUMN substance_key CHAR(64) NULL AFTER substance,
  ADD UNIQUE KEY uq_user_substance_key (user_id, substance_key);
ALTER TABLE allergies DROP INDEX uq_user_substance;
ALTER TABLE allergies MODIFY COLUMN substance VARCHAR(600) NOT NULL, MODIFY COLUMN reaction TEXT NULL;

-- ------------------------------------------------- added in version 4.1: safe to host

CREATE TABLE IF NOT EXISTS consent_records (            -- append-only: every consent given or withdrawn
    consent_id     INT AUTO_INCREMENT PRIMARY KEY,
    user_id        INT         NOT NULL,
    purpose        VARCHAR(12) NOT NULL,                  -- ACCOUNT / MEDILOCKER / REMINDERS
    action         VARCHAR(10) NOT NULL,                  -- GIVEN / WITHDRAWN
    notice_version INT         NOT NULL,                  -- which privacy notice the person saw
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

SHOW TABLES;   -- expect 27 tables
