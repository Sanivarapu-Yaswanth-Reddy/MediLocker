-- =====================================================================
-- 09_upgrade_v5.sql : for a database from version 4.2. Version 5.0 adds family profiles and
-- children's lockers, private (sensitive) records, share links, the document vault, medicine
-- dose times and a dose log, and the pilot measure "repeat tests avoided". Nothing is deleted.
--
-- MAKE A BACKUP FIRST (python ../dev/backup_db.py). Run it ONCE: a second run stops
-- at "Duplicate column name", which is harmless.
--
-- Run in a terminal:   mysql -u root -p < sql/09_upgrade_v5.sql
-- =====================================================================

USE healthcare;

ALTER TABLE users
  ADD COLUMN managed_by       INT      NULL AFTER abha_address,
  ADD COLUMN handover_hash    CHAR(64) NULL AFTER managed_by,
  ADD COLUMN handover_expires DATETIME NULL AFTER handover_hash;
ALTER TABLE conditions      ADD COLUMN is_sensitive BOOLEAN NOT NULL DEFAULT FALSE AFTER icd10_code;
ALTER TABLE medications     ADD COLUMN dose_times VARCHAR(40) NULL AFTER reason,
                            ADD COLUMN is_sensitive BOOLEAN NOT NULL DEFAULT FALSE AFTER dose_times;
ALTER TABLE consent_records ADD COLUMN given_by_user_id INT NULL AFTER notice_version;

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
