-- =====================================================================
-- 04_upgrade_v3.sql : for a database from version 2 (or version 1 after
-- 03_upgrade_existing.sql). Adds what version 3 needs: smoking status and
-- blood group, weight, waist, cigarettes and alcohol in the daily log, and
-- the tables for conditions, allergies, medicines and check-ups.
-- Nothing is deleted.
--
-- Run it ONCE, then run 02_reference_data.sql again for the 13 new tests.
-- Running it a second time gives "Duplicate column name", which is
-- harmless: it means the columns are already there.
--
-- Run in a terminal:   mysql -u root -p < sql/04_upgrade_v3.sql
-- =====================================================================

USE healthcare;

ALTER TABLE users
  ADD COLUMN smoking_status VARCHAR(10) NULL AFTER dietary_preference,
  ADD COLUMN blood_group    VARCHAR(3)  NULL AFTER smoking_status,
  ADD CONSTRAINT chk_smoking CHECK (smoking_status IN ('NEVER', 'FORMER', 'CURRENT')),
  ADD CONSTRAINT chk_blood   CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'));

ALTER TABLE lifestyle_records
  ADD COLUMN weight_kg      DECIMAL(5,1) NULL AFTER steps,
  ADD COLUMN waist_cm       DECIMAL(5,1) NULL AFTER weight_kg,
  ADD COLUMN cigarettes     INT          NULL AFTER waist_cm,
  ADD COLUMN alcohol_drinks DECIMAL(4,1) NULL AFTER cigarettes,
  ADD CONSTRAINT chk_weight  CHECK (weight_kg BETWEEN 25 AND 350),
  ADD CONSTRAINT chk_waist   CHECK (waist_cm BETWEEN 40 AND 250),
  ADD CONSTRAINT chk_cigs    CHECK (cigarettes BETWEEN 0 AND 200),
  ADD CONSTRAINT chk_alcohol CHECK (alcohol_drinks BETWEEN 0 AND 50);

-- ------------------------------------------------- added in version 3: health record and check-ups

CREATE TABLE IF NOT EXISTS conditions (
    condition_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT          NOT NULL,
    name         VARCHAR(100) NOT NULL,
    diagnosed_on DATE         NULL,
    is_active    BOOLEAN      NOT NULL DEFAULT TRUE,
    notes        VARCHAR(255) NULL,
    created_at   TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    KEY idx_cond_user (user_id)
);

CREATE TABLE IF NOT EXISTS allergies (
    allergy_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT          NOT NULL,
    substance  VARCHAR(100) NOT NULL,
    reaction   VARCHAR(255) NULL,
    severity   VARCHAR(10)  NOT NULL DEFAULT 'MILD',
    created_at TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_substance (user_id, substance),
    CONSTRAINT chk_allergy_sev CHECK (severity IN ('MILD', 'MODERATE', 'SEVERE'))
);

CREATE TABLE IF NOT EXISTS medications (
    medication_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT          NOT NULL,
    name          VARCHAR(100) NOT NULL,
    dose          VARCHAR(60)  NULL,                      -- e.g. 5 mg
    how_often     VARCHAR(60)  NULL,                      -- e.g. once a day
    kind          VARCHAR(12)  NOT NULL DEFAULT 'MEDICINE',
    reason        VARCHAR(100) NULL,                      -- what it is for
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
    notes      VARCHAR(255) NULL,
    created_at TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_check_day (user_id, check_key, done_on)
);

-- Your current profile weight becomes the first point of your weight history.
INSERT IGNORE INTO lifestyle_records (user_id, record_date, weight_kg)
SELECT user_id, CURDATE(), weight_kg FROM users WHERE weight_kg IS NOT NULL;
UPDATE lifestyle_records l JOIN users u ON u.user_id = l.user_id
SET l.weight_kg = u.weight_kg
WHERE l.record_date = CURDATE() AND l.weight_kg IS NULL AND u.weight_kg IS NOT NULL;

SHOW TABLES;   -- expect 12 tables
