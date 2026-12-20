-- =====================================================================
-- 05_upgrade_v3_2.sql : for a database from version 3 or 3.1. Adds the email
-- and reminder columns of version 3.2. Nothing is deleted.
--
-- Run it ONCE. Running it a second time gives "Duplicate column name",
-- which is harmless: it means the columns are already there.
--
-- Run in a terminal:   mysql -u root -p < sql/05_upgrade_v3_2.sql
-- =====================================================================

USE healthcare;

ALTER TABLE users
  ADD COLUMN email              VARCHAR(254) NULL AFTER blood_group,
  ADD COLUMN email_verified     BOOLEAN      NOT NULL DEFAULT FALSE AFTER email,
  ADD COLUMN reminders_enabled  BOOLEAN      NOT NULL DEFAULT FALSE AFTER email_verified,
  ADD COLUMN email_link_sent_at DATETIME     NULL AFTER reminders_enabled,
  ADD COLUMN last_reminder_at   DATETIME     NULL AFTER email_link_sent_at;

DESC users;
