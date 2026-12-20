-- =====================================================================
-- 03_upgrade_existing.sql : for the database you ALREADY have from the
-- first version of the project (Scripts A to E already run).
-- It adds the three columns the new login, lockout and password-reset
-- features need. Nothing is deleted.
--
-- Run it ONCE. Running it a second time gives "Duplicate column name",
-- which is harmless: it means the columns are already there.
--
-- Run in a terminal:   mysql -u root -p < sql/03_upgrade_existing.sql
-- =====================================================================

USE healthcare;

ALTER TABLE users
  ADD COLUMN recovery_hash VARCHAR(255) NULL AFTER password_hash,
  ADD COLUMN failed_logins INT NOT NULL DEFAULT 0,
  ADD COLUMN locked_until DATETIME NULL;

-- Activity levels saved before were not checked; make them valid.
UPDATE users SET activity_level = 'Sedentary'
WHERE activity_level IS NULL
   OR activity_level NOT IN ('Sedentary', 'Light', 'Moderate', 'Active');

-- Gender values must be upper case for the reference-range match.
UPDATE users SET gender = UPPER(gender);

-- Check: the three new columns should be listed.
DESC users;

-- Existing accounts have no recovery code yet. After logging in, open
-- Profile and press "Create a recovery code".
SELECT username, recovery_hash IS NOT NULL AS has_recovery_code FROM users;
