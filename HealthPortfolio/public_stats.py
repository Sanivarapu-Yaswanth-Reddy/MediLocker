"""Anonymised statistics, the kind a health department would get (version 5.0).

    python public_stats.py                    print the report
    python public_stats.py --html FILE.html   also write it as a page to share
    python public_stats.py --csv FILE.csv     also write the numbers as a spreadsheet

Only counts and percentages by age band and sex, never a row about one person. Any number below
SUPPRESS (5) is shown as "<5", and a percentage is only given when at least SUPPRESS people are
in the group, so a small group can't point to someone. Children's profiles are left out of the
adult measures. Nothing here leaves the computer unless you send the file.
"""
import csv
import html
import sys
from collections import Counter, defaultdict
from datetime import date, datetime

try:
    import config  # noqa: F401  your own settings, on your computer
except ImportError:  # on a host there is no config.py: settings come from environment variables
    import config_env
    sys.modules["config"] = config_env

from logic import calc_age  # noqa: E402

SUPPRESS = 5
AGE_BANDS = ((0, 17, "0-17"), (18, 29, "18-29"), (30, 44, "30-44"), (45, 59, "45-59"), (60, 74, "60-74"), (75, 200, "75+"))
ICD_CHAPTERS = (("A", "B", "Infections"), ("C", "D4", "Cancers"), ("D5", "D8", "Blood and anaemia"), ("E", "E", "Diabetes, thyroid and metabolism"),
                ("F", "F", "Mental health"), ("G", "G", "Nervous system"), ("H", "H", "Eye and ear"), ("I", "I", "Heart and circulation"),
                ("J", "J", "Breathing"), ("K", "K", "Digestion and liver"), ("L", "L", "Skin"), ("M", "M", "Bones and joints"),
                ("N", "N", "Kidney and urinary"), ("O", "O", "Pregnancy"), ("R", "R", "Symptoms and findings"))
# (label, test_id, threshold, meaning): share of people whose LATEST value is at or above the threshold
MEASURES = (("HbA1c 6.5% or more (diabetes range)", 6, 6.5), ("Systolic blood pressure 140 or more", 3, 140),
            ("LDL cholesterol 160 mg/dL or more", 34, 160), ("Fasting glucose 126 mg/dL or more", 5, 126))


def band(age):
    for lo, hi, label in AGE_BANDS:
        if lo <= age <= hi:
            return label
    return "?"


def chapter(code):
    code = (code or "").upper()
    for lo, hi, label in ICD_CHAPTERS:
        if lo <= code[:len(lo)] and code[:len(hi)] <= hi:
            return label
    return None


def show(n):
    return f"<{SUPPRESS}" if 0 < n < SUPPRESS else str(n)


def pct(part, whole):
    return "too few" if whole < SUPPRESS else f"{round(100 * part / whole)}%"


def build(people, conditions, latest, requests, today=None):
    """Pure: the report from plain rows (no database), so it can be tested.
    people: [{user_id, date_of_birth, gender, managed_by}]; conditions: [{user_id, icd10_code, is_active}];
    latest: {(user_id, test_id): value}; requests: [{kind, status}]."""
    today = today or date.today()
    adults = {p["user_id"]: p for p in people if calc_age(p["date_of_birth"], today) >= 18}
    out = {"generated": today.isoformat(), "people": show(len(people)), "adults": show(len(adults)),
           "children": show(len(people) - len(adults)), "tables": []}
    by_band = Counter((band(calc_age(p["date_of_birth"], today)), p["gender"]) for p in people)
    out["tables"].append(("People by age band and sex", ["Age band", "Female", "Male", "Other"],
                          [[b] + [show(by_band[(b, s)]) for s in ("FEMALE", "MALE", "OTHER")] for _, _, b in AGE_BANDS]))
    chap = defaultdict(set)
    for c in conditions:
        ch = chapter(c.get("icd10_code"))
        if ch and c.get("is_active") and c["user_id"] in adults:
            chap[ch].add(c["user_id"])
    out["tables"].append(("Adults with an active coded condition (ICD-10 chapter)", ["Group", "People", "Share of adults"],
                          [[label, show(len(chap[label])), pct(len(chap[label]), len(adults))] for _, _, label in ICD_CHAPTERS if chap[label]]))
    rows = []
    for label, tid, threshold in MEASURES:
        tested = [uid for (uid, t) in latest if t == tid and uid in adults]
        high = [uid for uid in tested if float(latest[(uid, tid)]) >= threshold]
        rows.append([label, show(len(tested)), pct(len(high), len(tested))])
    out["tables"].append(("Latest results of adults who recorded the test", ["Measure", "People tested", "Share at or above"], rows))
    kinds = Counter((r["kind"], r["status"]) for r in requests)
    total = len(requests)
    out["tables"].append(("MediLocker use", ["What", "Count"],
                          [["Hospital requests", show(total)],
                           ["approved", show(sum(v for (k, s), v in kinds.items() if s in ("APPROVED", "REVOKED") and k == "REQUEST"))],
                           ["refused", show(kinds[("REQUEST", "DENIED")])],
                           ["emergency (break-glass) uses", show(sum(v for (k, _), v in kinds.items() if k == "EMERGENCY"))]]))
    return out


def as_text(rep):
    lines = [f"MediLocker: anonymised statistics ({rep['generated']})",
             f"People: {rep['people']} ({rep['adults']} adults, {rep['children']} children). Numbers below {SUPPRESS} are shown as <{SUPPRESS}.", ""]
    for title, head, rows in rep["tables"]:
        lines.append(title)
        lines.append("  " + " | ".join(head))
        lines += ["  " + " | ".join(r) for r in rows] or ["  (nothing yet)"]
        lines.append("")
    return "\n".join(lines)


def as_html(rep):
    e = html.escape
    parts = [f"<!DOCTYPE html><html lang='en'><meta charset='utf-8'><title>Anonymised statistics</title>",
             "<body style='font-family:system-ui;max-width:760px;margin:24px auto;padding:0 16px'>",
             f"<h1>Anonymised statistics</h1><p>{e(rep['generated'])} · people {e(rep['people'])} ({e(rep['adults'])} adults, "
             f"{e(rep['children'])} children). Numbers below {SUPPRESS} are shown as &lt;{SUPPRESS}; percentages need {SUPPRESS} or more people.</p>"]
    for title, head, rows in rep["tables"]:
        parts.append(f"<h2>{e(title)}</h2><table border='1' cellpadding='6' style='border-collapse:collapse'><tr>"
                     + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>"
                     + "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>")
    parts.append("<p><small>Made by public_stats.py. No row is about one person.</small></p></body></html>")
    return "".join(parts)


def gather():
    from app import app
    from db import query
    with app.app_context():
        people = query("SELECT user_id, date_of_birth, gender, managed_by FROM users")
        conditions = query("SELECT user_id, icd10_code, is_active FROM conditions WHERE icd10_code IS NOT NULL")
        latest = {}
        for r in query("""SELECT user_id, test_id, `value` AS val, test_date FROM health_records
                          WHERE test_id IN (3, 5, 6, 34) ORDER BY test_date, record_id"""):
            latest[(r["user_id"], r["test_id"])] = r["val"]
        requests = query("SELECT kind, status FROM access_requests")
    return build(people, conditions, latest, requests)


def main(argv):
    rep = gather()
    print(as_text(rep))
    if "--html" in argv:
        path = argv[argv.index("--html") + 1]
        open(path, "w", encoding="utf-8").write(as_html(rep))
        print("Wrote", path)
    if "--csv" in argv:
        path = argv[argv.index("--csv") + 1]
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            for title, head, rows in rep["tables"]:
                w.writerow([title])
                w.writerow(head)
                w.writerows(rows)
                w.writerow([])
        print("Wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
