"""Re-scores the 44 MediLocker needs in MediLocker_Review.html (latest: version 5.0, the single large plan)
and updates the headline, tally and phase cards.

    python dev/rescore_review.py MediLocker_Review.html
"""
import json
import re
import sys

p = sys.argv[1]
s = open(p, encoding="utf-8").read()

NEW = {  # need text start -> (status, note)   (version 5.0)
    "Whole history in one place": ("Y", "Labs, conditions, medicines, allergies, signed hospital visit records, and a document vault for prescriptions, "
                                        "discharge papers, scans and vaccination cards (stored encrypted)."),
    "Upload old paper and PDF reports": ("Y", "Lab report PDFs and FHIR files fill the results form; any PDF, JPG or PNG can be kept in the "
                                              "document vault. Scans are stored but not read (OCR not built)."),
    "Keep sensitive records hidden unless I choose": ("Y", "Conditions, medicines and documents can be marked private: hospitals see them only when the "
                                                           "patient allows it for that visit; never in emergency access or share links."),
    "Indian languages and basic phones": ("P", "Hindi for the MediLocker journey and the full privacy notice, plus a Hindi leaflet and desk script; "
                                               "other pages English; no SMS (paid)."),
    "A parent manages a child's locker": ("Y", "Family profiles: a parent adds a child, switches to their record, and approves hospital requests; "
                                               "the parent's consent is recorded for the child."),
    "Control passes to the child at 18": ("Y", "At 18 the parent can no longer open the profile; a one-time handover code lets the young person "
                                               "claim it with their own password."),
    "Lab trends over time": ("Y", "The hospital view shows a trend line for every test, as the patient's charts do."),
    "Anonymised statistics for disease surveillance": ("P", "public_stats.py gives counts by age band and sex (ICD-10 groups, high HbA1c, BP, LDL, "
                                                            "MediLocker use) with numbers under 5 hidden; no live feed to a health department."),
}
seen = set()


def fix(m):
    area, need, status, prio, note = json.loads("[" + m.group(1) + "]")
    for key, (st, nt) in NEW.items():
        if need.startswith(key):
            seen.add(key)
            return json.dumps([area, need, st, prio, nt], ensure_ascii=False) + m.group(2)
    return m.group(0)


start = s.index("const M=[")
end = s.index("\n];", start)
block = re.sub(r'^\[(\d,\s?".*?")\](,?)$', fix, s[start:end], flags=re.M)
assert seen == set(NEW), set(NEW) - seen
s = s[:start] + block + s[end:]

M = json.loads("[" + s[start + len("const M=["):s.index("\n];", start)].strip().rstrip(",") + "]")
t = {"Y": 0, "P": 0, "N": 0}
for row in M:
    t[row[2]] += 1
print(len(M), t)


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep('<h1>MediLocker phase 3 is built: the app now meets 29 of 44 needs, up from 5</h1>',
    f'<h1>Version 5.0 is built: the app now meets {t["Y"]} of 44 MediLocker needs, up from 5</h1>')
rep('''<p class="lead">Version 4.2 (7 December 2026) adds the national data standards:''',
    '''<p class="lead">Version 5.0 (7 December 2026) adds family profiles and children's lockers with handover at 18, private records, share links for a doctor or carer, an encrypted document vault, phone health app import, a medicine chart, anonymised statistics, hospital pilot measures, a pilot kit and Hindi. Version 4.2 added the national data standards:''')
rep('<div class="fg y"><b id="fY">29</b><span>Met</span></div>', f'<div class="fg y"><b id="fY">{t["Y"]}</b><span>Met</span></div>')
rep('<div class="fg p"><b id="fP">9</b><span>Partly</span></div>', f'<div class="fg p"><b id="fP">{t["P"]}</b><span>Partly</span></div>')
rep('<div class="fg n"><b id="fN">6</b><span>Missing</span></div>', f'<div class="fg n"><b id="fN">{t["N"]}</b><span>Missing</span></div>')
rep('''two-person break-glass. 9 needs are partly met and 6 remain,''', f'''two-person break-glass. {t["P"]} needs are partly met and {t["N"]} remain,''')
s = re.sub(r'<p class="small">Re-scored against HealthPortfolio v4\.2 \(.*?\) on 7 December 2026, after 110 unit tests, 440 scenario checks and 355 attack checks passed on SQLite and MySQL 8\. Earlier:',
           '<p class="small">Re-scored against HealthPortfolio v5.0 (app.py, medilocker.py, family.py, documents.py, sharing.py, phone_import.py, '
           'public_stats.py, i18n.py, standards.py, fhir_export.py, sql/, templates/, pilot/) on 7 December 2026, after 121 unit tests, 527 scenario '
           'checks and 445 attack checks passed on SQLite and MySQL 8. Earlier: v4.2 29 met, 9 partly, 6 missing;', s, count=1)
assert "v4.2 29 met" in s
rep('''<div class="ph"><span class="w">Phase 4 · affiliation</span><h3>Pilot and certify</h3>''',
    '''<div class="ph"><span class="w">Phase 4 · prepared in v5.0 (pilot next)</span><h3>Pilot and certify</h3>''')
open(p, "w", encoding="utf-8").write(s)
print("review page updated")
