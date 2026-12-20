-- =====================================================================
-- 08_upgrade_standards.sql : for a database from version 4.1. Version 4.2 adds health data
-- standards: an ICD-10 code on conditions and hospital visit records, an ABHA address for
-- people, and an HPR ID (Healthcare Professionals Registry) for staff. LOINC codes for the
-- tests live in standards.py, so the tests table does not change. Nothing is deleted.
--
-- MAKE A BACKUP FIRST (python ../dev/backup_db.py). Run it ONCE: a second run stops
-- at "Duplicate column name", which is harmless.
--
-- Run in a terminal:   mysql -u root -p < sql/08_upgrade_standards.sql
-- =====================================================================

USE healthcare;

ALTER TABLE users         ADD COLUMN abha_address VARCHAR(200) NULL AFTER abha_number;
ALTER TABLE conditions    ADD COLUMN icd10_code   VARCHAR(7)   NULL AFTER notes;
ALTER TABLE visit_records ADD COLUMN icd10_code   VARCHAR(7)   NULL AFTER diagnosis;
ALTER TABLE staff         ADD COLUMN hpr_id       VARCHAR(40)  NULL AFTER registration_no;

SELECT 'version 4.2 columns added' AS done;
