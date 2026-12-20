"""Builds sql/02_reference_data.sql from the original reference file, so the
62 guidance rows and 41 ranges are copied exactly, not retyped."""
import re
import sys

md_path, out_path = sys.argv[1], sys.argv[2]
md = open(md_path, encoding="utf-8").read()


def block_after(heading):
    i = md.index(heading)
    m = re.search(r"```sql\n(.*?)```", md[i:], re.S)
    return m.group(1)


guidance = block_after("### 4.4 Script B")
ranges = block_after("### 4.5 Script C")
tests_table = md[md.index("### 4.2 The 35 tests"):md.index("### 4.3")]
tests = re.findall(r"^\| (\d+) \| (\d+) \| (.+?) \| (.+?) \|$", tests_table, re.M)
assert len(tests) == 35, len(tests)

# drop the USE lines; one USE at the top is enough
guidance = guidance.replace("USE healthcare;\n\n", "")
ranges = ranges.replace("USE healthcare;\n\n", "")
# TRUNCATE fails when another table has a foreign key to reference_ranges in some setups; DELETE always works
ranges = ranges.replace("TRUNCATE TABLE reference_ranges;",
                        "DELETE FROM reference_ranges;\nALTER TABLE reference_ranges AUTO_INCREMENT = 1;")

test_rows = ",\n".join(f"({tid}, {cid}, '{name}', '{unit}')" for tid, cid, name, unit in tests)

out = f"""-- =====================================================================
-- 02_reference_data.sql : categories, the 35 tests, reference ranges and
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
(5, 'Lipids');

-- ---------------------------------------------------------------- the 35 tests (ids matter)
INSERT IGNORE INTO test_types (test_id, category_id, test_name, unit) VALUES
{test_rows};

SELECT COUNT(*) AS total_tests FROM test_types;   -- expect 35

-- ---------------------------------------------------------------- reference ranges (41 rows)
{ranges.strip()}

-- ---------------------------------------------------------------- guidance (62 rows)
{guidance.strip()}
"""
open(out_path, "w", encoding="utf-8", newline="\n").write(out)
print("ok", len(tests), "tests")
