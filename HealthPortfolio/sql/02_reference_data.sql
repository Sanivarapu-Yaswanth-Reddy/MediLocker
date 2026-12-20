-- =====================================================================
-- 02_reference_data.sql : categories, the 48 tests, reference ranges and
-- guidance. Safe to run again at any time: categories and tests are only
-- added if missing, and ranges and guidance are replaced with this list.
--
-- Run in a terminal:   mysql -u root -p --default-character-set=utf8mb4 < sql/02_reference_data.sql
-- =====================================================================

USE healthcare;
SET NAMES utf8mb4;

-- ---------------------------------------------------------------- categories
INSERT IGNORE INTO test_categories (category_id, category_name) VALUES
(1, 'Vitals'),
(2, 'Blood Tests'),
(3, 'Vitamins'),
(4, 'Minerals'),
(5, 'Lipids'),
(6, 'Kidney'),
(7, 'Liver'),
(8, 'Thyroid');

-- ---------------------------------------------------------------- the 48 tests (ids matter)
INSERT IGNORE INTO test_types (test_id, category_id, test_name, unit) VALUES
(1, 1, 'Body Temperature', '°C'),
(2, 1, 'Resting Heart Rate', 'bpm'),
(3, 1, 'Systolic Blood Pressure', 'mmHg'),
(4, 1, 'Diastolic Blood Pressure', 'mmHg'),
(5, 2, 'Fasting Blood Glucose', 'mg/dL'),
(6, 2, 'HbA1c', '%'),
(7, 2, 'Hemoglobin', 'g/dL'),
(8, 2, 'RBC Count', 'million/µL'),
(9, 2, 'WBC Count', 'cells/µL'),
(10, 2, 'Platelet Count', 'cells/µL'),
(11, 2, 'Hematocrit', '%'),
(12, 3, 'Vitamin A (Retinol)', 'µg/dL'),
(13, 3, 'Vitamin B1 (Thiamine)', 'nmol/L'),
(14, 3, 'Vitamin B2 (Riboflavin)', 'ng/mL'),
(15, 3, 'Vitamin B3 (Niacinamide)', 'ng/mL'),
(16, 3, 'Vitamin B5 (Pantothenic Acid)', 'ng/mL'),
(17, 3, 'Vitamin B6 (Pyridoxine)', 'ng/mL'),
(18, 3, 'Vitamin B7 (Biotin)', 'ng/mL'),
(19, 3, 'Vitamin B9 (Folate)', 'ng/mL'),
(20, 3, 'Vitamin B12 (Cobalamin)', 'pg/mL'),
(21, 3, 'Vitamin C (Ascorbic Acid)', 'mg/dL'),
(22, 3, 'Vitamin D', 'ng/mL'),
(23, 3, 'Vitamin E', 'mg/L'),
(24, 3, 'Vitamin K', 'ng/mL'),
(25, 4, 'Calcium', 'mg/dL'),
(26, 4, 'Magnesium', 'mg/dL'),
(27, 4, 'Ferritin', 'ng/mL'),
(28, 4, 'Sodium', 'mmol/L'),
(29, 4, 'Potassium', 'mmol/L'),
(30, 4, 'Chloride', 'mmol/L'),
(31, 4, 'Iron', 'µg/dL'),
(32, 5, 'Total Cholesterol', 'mg/dL'),
(33, 5, 'HDL Cholesterol', 'mg/dL'),
(34, 5, 'LDL Cholesterol', 'mg/dL'),
(35, 5, 'Triglycerides', 'mg/dL'),
-- added in version 3
(36, 6, 'Creatinine', 'mg/dL'),
(37, 6, 'eGFR', 'mL/min/1.73m²'),
(38, 6, 'Blood Urea Nitrogen (BUN)', 'mg/dL'),
(39, 6, 'Urine Albumin-Creatinine Ratio', 'mg/g'),
(40, 6, 'Uric Acid', 'mg/dL'),
(41, 7, 'ALT (SGPT)', 'U/L'),
(42, 7, 'AST (SGOT)', 'U/L'),
(43, 7, 'Total Bilirubin', 'mg/dL'),
(44, 7, 'Albumin', 'g/dL'),
(45, 7, 'Alkaline Phosphatase', 'U/L'),
(46, 8, 'TSH', 'mIU/L'),
(47, 8, 'Free T4', 'ng/dL'),
(48, 2, 'C-Reactive Protein (CRP)', 'mg/L');

SELECT COUNT(*) AS total_tests FROM test_types;   -- expect 48

-- ---------------------------------------------------------------- reference ranges (58 rows)
DELETE FROM reference_ranges;
ALTER TABLE reference_ranges AUTO_INCREMENT = 1;

INSERT INTO reference_ranges
(test_id, minimum_value, maximum_value, applicable_gender, age_min, age_max)
VALUES
-- Vitals
(1,  36.5,     37.3,     'ALL',    18, 120),
(2,  60.0,     100.0,    'ALL',    18, 120),
(3,  90.0,     120.0,    'ALL',    18, 120),
(4,  60.0,     80.0,     'ALL',    18, 120),
-- Blood tests
(5,  70.0,     99.0,     'ALL',    18, 120),
(6,  4.0,      5.6,      'ALL',    18, 120),
(7,  13.8,     17.2,     'MALE',   18, 120),
(7,  12.1,     15.1,     'FEMALE', 18, 120),
(8,  4.7,      6.1,      'MALE',   18, 120),
(8,  4.2,      5.4,      'FEMALE', 18, 120),
(9,  4500.0,   11000.0,  'ALL',    18, 120),
(10, 150000.0, 400000.0, 'ALL',    18, 120),
(11, 40.7,     50.3,     'MALE',   18, 120),
(11, 36.1,     44.3,     'FEMALE', 18, 120),
-- Vitamins (test 18, biotin, has no range on purpose)
(12, 32.5,     78.0,     'ALL',    18, 120),
(13, 70.0,     180.0,    'ALL',    18, 120),
(14, 1.0,      19.0,     'ALL',    18, 120),
(15, 5.0,      48.0,     'ALL',    18, 120),
(16, 37.0,     147.0,    'ALL',    18, 120),
(17, 3.4,      65.2,     'ALL',    18, 120),
(19, 4.0,      NULL,     'ALL',    18, 120),
(20, 180.0,    914.0,    'ALL',    18, 120),
(21, 0.4,      2.0,      'ALL',    18, 120),
(22, 20.0,     50.0,     'ALL',    18, 120),
(23, 5.5,      17.0,     'ALL',    18, 120),
(24, 0.1,      2.2,      'ALL',    18, 120),
-- Minerals
(25, 8.8,      10.3,     'ALL',    18, 120),
(26, 1.7,      2.2,      'ALL',    18, 120),
(27, 31.0,     409.0,    'MALE',   18, 120),
(27, 6.0,      175.0,    'FEMALE', 18, 50),
(27, 11.0,     328.0,    'FEMALE', 51, 120),
(28, 136.0,    144.0,    'ALL',    18, 120),
(29, 3.7,      5.2,      'ALL',    18, 120),
(30, 96.0,     106.0,    'ALL',    18, 120),
(31, 59.0,     158.0,    'MALE',   18, 120),
(31, 37.0,     145.0,    'FEMALE', 18, 120),
-- Lipids (adults 20+)
(32, 0.0,      199.9,    'ALL',    20, 120),
(33, 40.0,     NULL,     'MALE',   20, 120),
(33, 50.0,     NULL,     'FEMALE', 20, 120),
(34, 0.0,      99.9,     'ALL',    20, 120),
(35, 0.0,      149.9,    'ALL',    20, 120),
-- kidney
(36, 0.74,     1.35,     'MALE',   18, 120),
(36, 0.59,     1.04,     'FEMALE', 18, 120),
(37, 60.0,     NULL,     'ALL',    18, 120),
(38, 7.0,      20.0,     'ALL',    18, 120),
(39, 0.0,      29.9,     'ALL',    18, 120),
(40, 3.4,      7.0,      'MALE',   18, 120),
(40, 2.4,      6.0,      'FEMALE', 18, 120),
-- liver
(41, 7.0,      55.0,     'MALE',   18, 120),
(41, 7.0,      45.0,     'FEMALE', 18, 120),
(42, 8.0,      48.0,     'MALE',   18, 120),
(42, 8.0,      43.0,     'FEMALE', 18, 120),
(43, 0.1,      1.2,      'ALL',    18, 120),
(44, 3.5,      5.0,      'ALL',    18, 120),
(45, 44.0,     147.0,    'ALL',    18, 120),
-- thyroid and inflammation
(46, 0.4,      4.5,      'ALL',    18, 120),
(47, 0.9,      1.7,      'ALL',    18, 120),
(48, 0.0,      10.0,     'ALL',    18, 120);

SELECT COUNT(*) AS total_ranges FROM reference_ranges;   -- expect 58
SELECT * FROM reference_ranges ORDER BY range_id;

-- ---------------------------------------------------------------- guidance (82 rows)
DELETE FROM guidance;
ALTER TABLE guidance AUTO_INCREMENT = 1;

CREATE TEMPORARY TABLE tmp_g (
  test_name VARCHAR(100), status VARCHAR(10),
  food TEXT, lifestyle TEXT, doctor VARCHAR(255),
  PRIMARY KEY (test_name, status)   -- managed MySQL hosts often require a primary key on every table
);

INSERT INTO tmp_g VALUES
-- VITALS
('Body Temperature','LOW','Warm drinks and regular meals.','Keep warm, rest, and dress in layers.','See a doctor if it stays low or you feel unwell.'),
('Body Temperature','HIGH','Drink plenty of fluids; eat light meals.','Rest and avoid heavy activity.','See a doctor if fever lasts more than 2-3 days or is very high.'),
('Resting Heart Rate','LOW',NULL,'Common in fit people; no action needed if you feel well.','See a doctor if you feel dizzy, faint or very tired.'),
('Resting Heart Rate','HIGH','Limit caffeine and energy drinks.','Manage stress, sleep well, stay hydrated and exercise regularly.','See a doctor if it stays high at rest.'),
('Systolic Blood Pressure','LOW','Drink enough water; do not skip meals.','Stand up slowly from sitting or lying down.','See a doctor if you feel dizzy or faint.'),
('Systolic Blood Pressure','HIGH','Eat less salt and processed food; eat more fruit, vegetables and potassium-rich foods.','Exercise regularly, manage weight, limit alcohol, avoid smoking.','Repeated high readings should be checked by a doctor.'),
('Diastolic Blood Pressure','LOW','Drink enough water; do not skip meals.','Stand up slowly from sitting or lying down.','See a doctor if you feel dizzy or faint.'),
('Diastolic Blood Pressure','HIGH','Eat less salt and processed food; eat more fruit, vegetables and potassium-rich foods.','Exercise regularly, manage weight, limit alcohol, avoid smoking.','Repeated high readings should be checked by a doctor.'),
-- BLOOD TESTS
('Fasting Blood Glucose','LOW','Eat regular meals; include complex carbohydrates.','Do not skip meals, especially before exercise.','See a doctor if low readings keep happening.'),
('Fasting Blood Glucose','HIGH','Cut sugary drinks and sweets; choose whole grains, vegetables and fiber.','Walk or exercise daily, manage weight, sleep well.','Repeated high fasting values should be checked for diabetes.'),
('HbA1c','HIGH','Cut sugary drinks and refined carbohydrates; eat more fiber and vegetables.','Exercise regularly and manage weight.','A high HbA1c needs a doctor review.'),
('Hemoglobin','LOW','Eat iron-rich foods (lentils, spinach, liver, red meat) with vitamin C foods.','Avoid tea or coffee with meals, as they reduce iron absorption.','The cause of low hemoglobin should be identified by a doctor.'),
('Hemoglobin','HIGH','Stay well hydrated.','Avoid smoking; dehydration can raise the reading.','See a doctor if it stays high.'),
('RBC Count','LOW','Eat foods rich in iron, vitamin B12 and folate.',NULL,'See a doctor to find the cause.'),
('RBC Count','HIGH','Stay well hydrated.','Avoid smoking.','See a doctor if it stays high.'),
('WBC Count','LOW',NULL,'Rest and practise good hygiene to avoid infections.','Needs a doctor review.'),
('WBC Count','HIGH',NULL,'Rest and avoid self-medicating.','Often caused by infection or inflammation; needs a doctor review.'),
('Platelet Count','LOW',NULL,'Avoid activities with a high risk of injury.','Needs a doctor review.'),
('Platelet Count','HIGH',NULL,NULL,'Needs a doctor review.'),
('Hematocrit','LOW','Eat iron-rich foods with vitamin C foods.','Avoid tea or coffee with meals.','See a doctor to find the cause.'),
('Hematocrit','HIGH','Stay well hydrated.','Avoid smoking.','See a doctor if it stays high.'),
-- VITAMINS
('Vitamin A (Retinol)','LOW','Eat carrots, sweet potato, spinach, eggs, milk and liver.',NULL,'See a doctor if you have night vision problems.'),
('Vitamin A (Retinol)','HIGH','Reduce liver and vitamin A-rich foods.','Stop vitamin A supplements unless your doctor advised them.','High vitamin A can be harmful; see a doctor.'),
('Vitamin B1 (Thiamine)','LOW','Eat whole grains, oats, lentils, peanuts and sunflower seeds.','Limit alcohol.','See a doctor if you have numbness or tingling.'),
('Vitamin B2 (Riboflavin)','LOW','Eat milk, curd, eggs, almonds and mushrooms.',NULL,NULL),
('Vitamin B3 (Niacinamide)','LOW','Eat chicken, fish, peanuts, mushrooms and whole grains.',NULL,NULL),
('Vitamin B3 (Niacinamide)','HIGH',NULL,'Stop niacin supplements unless your doctor advised them.','See a doctor if you take high-dose supplements.'),
('Vitamin B5 (Pantothenic Acid)','LOW','Eat eggs, avocado, mushrooms, sunflower seeds and whole grains.',NULL,NULL),
('Vitamin B6 (Pyridoxine)','LOW','Eat bananas, potatoes, chickpeas, fish and chicken.',NULL,NULL),
('Vitamin B6 (Pyridoxine)','HIGH',NULL,'Avoid high-dose B6 supplements.','Long-term high doses can affect nerves; see a doctor.'),
('Vitamin B7 (Biotin)','LOW','Eat eggs (cooked), nuts and seeds.','Avoid eating raw egg whites regularly.',NULL),
('Vitamin B7 (Biotin)','HIGH',NULL,'Biotin supplements (hair and nail products) can raise this result.','Tell your doctor about supplements; biotin can also interfere with other lab tests.'),
('Vitamin B9 (Folate)','LOW','Eat leafy greens, lentils, chickpeas, oranges and avocado.','Limit alcohol.','Folate is especially important when planning pregnancy; ask a doctor.'),
('Vitamin B9 (Folate)','HIGH',NULL,'Review any folic acid supplements.','High folate can hide a vitamin B12 deficiency; see a doctor.'),
('Vitamin B12 (Cobalamin)','LOW','Eat milk, curd, eggs, fish and meat; vegetarians should consider fortified foods.',NULL,'A doctor may advise a supplement or injections.'),
('Vitamin B12 (Cobalamin)','HIGH',NULL,'Review any B12 supplements.','See a doctor if you are not taking supplements.'),
('Vitamin C (Ascorbic Acid)','LOW','Eat guava, oranges, bell peppers, broccoli and other fresh fruit and vegetables.','Avoid smoking.',NULL),
('Vitamin C (Ascorbic Acid)','HIGH',NULL,'Reduce vitamin C supplements.','See a doctor if you take large doses.'),
('Vitamin D','LOW','Eat fatty fish, eggs and fortified milk.','Get safe sun exposure for 15-30 minutes a few times a week.','A doctor should decide the supplement dose.'),
('Vitamin D','HIGH',NULL,'Stop vitamin D supplements until reviewed.','High vitamin D can raise calcium; see a doctor.'),
('Vitamin E','LOW','Eat almonds, sunflower seeds, peanuts and vegetable oils.',NULL,NULL),
('Vitamin E','HIGH',NULL,'Avoid high-dose vitamin E supplements.','See a doctor, especially if you take blood thinners.'),
('Vitamin K','LOW','Eat spinach, broccoli and other leafy greens.',NULL,'Tell your doctor if you take blood thinners.'),
('Vitamin K','HIGH',NULL,'Keep your leafy green intake steady if you take blood thinners.','See a doctor if you take blood thinners.'),
-- MINERALS
('Calcium','LOW','Eat milk, curd, paneer, sesame seeds, almonds, tofu and sardines.','Do weight-bearing exercise and get safe sun exposure.','A doctor may check vitamin D, kidney and hormone causes.'),
('Calcium','HIGH',NULL,'Drink enough water; avoid calcium and vitamin D supplements until reviewed.','Needs a doctor review.'),
('Magnesium','LOW','Eat nuts, seeds, whole grains, legumes and leafy greens.',NULL,'See a doctor if it stays low.'),
('Magnesium','HIGH',NULL,'Avoid magnesium supplements and antacids until reviewed.','Needs a doctor review; kidneys may be involved.'),
('Ferritin','LOW','Eat iron-rich foods (lentils, spinach, liver, red meat) with vitamin C foods.','Avoid tea or coffee with meals.','A doctor should find the cause, such as blood loss.'),
('Ferritin','HIGH',NULL,'Do not take iron supplements.','Can be caused by inflammation or iron overload; needs a doctor review.'),
('Iron','LOW','Eat iron-rich foods (lentils, spinach, liver, red meat) with vitamin C foods.','Avoid tea or coffee with meals.','A doctor should find the cause.'),
('Iron','HIGH',NULL,'Do not take iron supplements until reviewed.','Needs a doctor review.'),
('Sodium','LOW',NULL,NULL,'Needs a doctor review.'),
('Sodium','HIGH',NULL,'Drink enough water.','Needs a doctor review.'),
('Potassium','LOW','Eat bananas, potatoes, spinach, beans and oranges.',NULL,'See a doctor if you have weakness or palpitations.'),
('Potassium','HIGH',NULL,'Avoid potassium supplements and salt substitutes.','Needs a prompt doctor review.'),
('Chloride','LOW',NULL,NULL,'Needs a doctor review.'),
('Chloride','HIGH',NULL,'Drink enough water.','Needs a doctor review.'),
-- LIPIDS
('Total Cholesterol','HIGH','Eat oats, beans, fruit, vegetables and nuts; cut fried and processed foods.','Exercise about 150 minutes a week; avoid smoking.','See a doctor if it stays high.'),
('HDL Cholesterol','LOW','Choose healthy fats such as nuts, seeds and fish.','Exercise regularly, avoid smoking, manage weight.','See a doctor if it stays low.'),
('LDL Cholesterol','HIGH','Eat oats, beans, fruit and vegetables; limit fried food, butter and red meat.','Exercise about 150 minutes a week; avoid smoking.','See a doctor if it stays high.'),
('Triglycerides','HIGH','Cut sugary drinks, sweets and refined carbohydrates; eat fish and vegetables.','Limit alcohol and exercise regularly.','See a doctor if it stays high.'),
-- KIDNEY
('Creatinine','LOW',NULL,'Often linked to low muscle mass; strength exercise helps.','Usually not a concern on its own; mention it to your doctor.'),
('Creatinine','HIGH','Do not take creatine or extra protein powders; keep salt low.','Drink enough water; avoid painkillers such as ibuprofen unless a doctor advised them.','A high creatinine needs a doctor review of your kidney function.'),
('eGFR','LOW','Limit salt and processed food; ask before taking protein or herbal supplements.','Keep blood pressure and blood sugar in control; avoid regular painkillers such as ibuprofen.','An eGFR under 60 needs a doctor review, especially if it stays low for 3 months.'),
('Blood Urea Nitrogen (BUN)','LOW','Eat enough protein: lentils, eggs, dairy or fish.',NULL,'Usually not serious; mention it to your doctor.'),
('Blood Urea Nitrogen (BUN)','HIGH','Drink enough water; very high-protein diets can raise it.',NULL,'See a doctor if it stays high, together with your creatinine.'),
('Urine Albumin-Creatinine Ratio','HIGH','Limit salt; choose vegetables, fruit and whole grains.','Keep blood pressure and blood sugar in control; stop smoking.','Albumin in the urine is an early kidney warning sign; a doctor should repeat the test and review it.'),
('Uric Acid','LOW',NULL,NULL,'Usually not a concern; mention it to your doctor.'),
('Uric Acid','HIGH','Limit red meat, organ meat, shellfish, sugary drinks and beer; drink plenty of water.','Lose weight slowly if overweight; limit alcohol.','See a doctor if you have joint pain or swelling, or kidney stones.'),
-- LIVER
('ALT (SGPT)','HIGH','Cut sugary drinks, fried food and refined carbohydrates.','Avoid alcohol; lose weight slowly if overweight; do not take extra paracetamol or herbal remedies.','A raised ALT should be repeated and reviewed by a doctor.'),
('AST (SGOT)','HIGH','Cut sugary drinks, fried food and refined carbohydrates.','Avoid alcohol. Hard exercise in the days before the test can also raise AST.','A raised AST should be repeated and reviewed by a doctor.'),
('Total Bilirubin','HIGH',NULL,'Avoid alcohol.','See a doctor, especially if your skin or eyes look yellow.'),
('Albumin','LOW','Eat enough protein: lentils, eggs, dairy, fish or chicken.',NULL,'Low albumin can come from liver, kidney or nutrition problems; see a doctor.'),
('Albumin','HIGH','Drink enough water.',NULL,'Usually caused by dehydration; repeat the test after drinking normally.'),
('Alkaline Phosphatase','LOW','Eat foods with zinc and magnesium: nuts, seeds and whole grains.',NULL,'Usually not serious; mention it to your doctor.'),
('Alkaline Phosphatase','HIGH',NULL,NULL,'Can come from the liver or the bones; a doctor can tell which.'),
-- THYROID AND INFLAMMATION
('TSH','LOW','Avoid iodine and kelp supplements unless a doctor advised them.',NULL,'A low TSH can mean an overactive thyroid; see a doctor, especially with a fast heartbeat or weight loss.'),
('TSH','HIGH','Use iodised salt; do not take iodine or kelp supplements without advice.',NULL,'A high TSH can mean an underactive thyroid; a doctor should repeat it together with Free T4.'),
('Free T4','LOW',NULL,NULL,'Needs a doctor review together with TSH.'),
('Free T4','HIGH',NULL,'Biotin supplements can disturb thyroid tests; ask your doctor about stopping them 2 days before a test.','Needs a doctor review together with TSH.'),
('C-Reactive Protein (CRP)','HIGH','Eat more vegetables, fruit, whole grains and fish; cut processed food.','Rest if you are unwell; regular exercise and not smoking lower it over time.','A high CRP shows inflammation or infection; see a doctor, especially with fever or pain.');

INSERT INTO guidance (test_id, status, food_advice, lifestyle_advice, doctor_note)
SELECT t.test_id, g.status, g.food, g.lifestyle, g.doctor
FROM tmp_g g
JOIN test_types t ON t.test_name = g.test_name;

-- Names that did not match (expect empty)
SELECT g.test_name, g.status FROM tmp_g g
LEFT JOIN test_types t ON t.test_name = g.test_name
WHERE t.test_id IS NULL;

-- Total rows (expect 82)
SELECT COUNT(*) AS total_guidance FROM guidance;

DROP TEMPORARY TABLE tmp_g;
