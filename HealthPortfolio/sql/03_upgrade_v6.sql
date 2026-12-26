-- =====================================================================
-- 03_upgrade_v6.sql : takes a version 5 database to version 6.
--
-- Version 6 keeps the personal health record and the doctor's report link,
-- and takes out the hospital side, the medicine chart, dose ticking, the
-- "private" mark and the age-based check-up plan (doctor visits replace it).
-- This deletes the hospital tables and their data. Make an encrypted
-- backup first. Run it once:   mysql -u root -p < sql/03_upgrade_v6.sql
-- =====================================================================

USE healthcare;

-- every share link now opens the one doctor's report
UPDATE share_links SET scopes = 'report';

-- tables that point to others first, then the tables they point to
DROP TABLE IF EXISTS result_reuse;
DROP TABLE IF EXISTS dose_log;
DROP TABLE IF EXISTS access_log_archive;
DROP TABLE IF EXISTS hospital_terms;
DROP TABLE IF EXISTS reported_history;
DROP TABLE IF EXISTS visit_records;
DROP TABLE IF EXISTS access_log;
DROP TABLE IF EXISTS lookup_attempts;
DROP TABLE IF EXISTS access_requests;
DROP TABLE IF EXISTS guardian_links;
DROP TABLE IF EXISTS staff;
DROP TABLE IF EXISTS hospitals;

DELETE FROM user_sessions WHERE kind <> 'user';
DELETE FROM consent_records WHERE purpose = 'MEDILOCKER';

ALTER TABLE users       DROP COLUMN locker_id, DROP COLUMN locker_enabled, DROP COLUMN nominee_link_id;
ALTER TABLE medications DROP COLUMN dose_times, DROP COLUMN is_sensitive;
ALTER TABLE conditions  DROP COLUMN is_sensitive;
ALTER TABLE users       DROP COLUMN abha_number, DROP COLUMN abha_address;
ALTER TABLE documents   DROP COLUMN is_sensitive;

-- check-ups: the age-based plan's "done" marks go; doctor visits take their place
DROP TABLE IF EXISTS checkups_done;
CREATE TABLE IF NOT EXISTS doctor_visits (
    visit_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT          NOT NULL,
    visit_date DATE         NOT NULL,
    doctor     VARCHAR(600) NOT NULL,
    reason     VARCHAR(600) NULL,
    notes      TEXT         NULL,
    next_visit DATE         NULL,
    created_at TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_visit_user (user_id, visit_date)
);

SHOW TABLES;   -- expect 20 tables

-- only two consent purposes are left
ALTER TABLE consent_records DROP CHECK chk_consent_purpose;
ALTER TABLE consent_records ADD CONSTRAINT chk_consent_purpose CHECK (purpose IN ('ACCOUNT', 'REMINDERS'));

-- version 6.1: linked family accounts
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
