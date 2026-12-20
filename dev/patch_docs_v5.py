"""One-off: version 5.0 updates to SECURITY.md, the share README and the MediLocker Review re-score helper."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, pairs):
    p = os.path.join(ROOT, path)
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:80])
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8").write(s)


edit("HealthPortfolio/SECURITY.md", [
    ("# Security of Health Portfolio and MediLocker (version 4.1)", "# Security of Health Portfolio and MediLocker (version 5.0)"),
    ('''| Backups | `dev/backups/*.sql.enc` | A full copy of everything above |''',
     '''| Backups | `dev/backups/*.sql.enc` | A full copy of everything above |
| Documents | `documents` table, encrypted | Scans, prescriptions and discharge papers: often the most sensitive files |
| Share links and children's profiles | `share_links`, `users.managed_by` | A link or a parent's account opens someone else's record |'''),
    ('''| Someone who copies a session cookie | Stay logged in after the person logs out | Server-side session list: logout and idle timeout delete it, so the copy stops working |''',
     '''| Someone who copies a session cookie | Stay logged in after the person logs out | Server-side session list: logout and idle timeout delete it, so the copy stops working |
| Someone who gets a share link | See more, or for longer, than meant | Chosen sections only, never private records, expiry, optional PIN (5 tries), the patient sees every opening and can end it; only a keyed hash is stored |
| Someone uploading a hostile file | Run a script through a "PDF", or attack the XML reader | Type checked from the first bytes (PDF, JPEG, PNG only), 6 MB limit, files encrypted and served only as attachments with `sandbox` CSP; Apple Health XML read with `defusedxml` |
| A parent after their child turns 18 | Keep reading an adult's record | At 18 the parent can no longer open the profile; the young person claims it with a one-time code and decides whether the parent stays as a guardian |'''),
    ('''## 4. Test results (7 Dec 2026)''', '''## 4. Test results (7 Dec 2026, version 5.0)

Version 5.0 results: **445 attack checks, 0 findings** (SQLite; 439 on MySQL), 527 scenario checks and 121 unit tests pass on SQLite
and MySQL. The attack suite now also tries other people's documents, share links, children's profiles and doses, disguised and
oversized uploads, forged "acting for" cookies and guessed share links. bandit: 0 high; its XML warnings were fixed by switching
to `defusedxml`; the remaining SQL warnings were reviewed (names from fixed lists only). pip-audit: no known vulnerabilities
(defusedxml 0.7.1 added). The table below is from version 4.1.

### Version 4.1 results'''),
    ('''- **Legal review.**''', '''- **Share links are bearer links.** Anyone holding the link (and the PIN, if set) can open it until it expires or is ended. The patient
  is told this on the Share page, and every opening is listed.
- **Hindi is partial.** The patient's MediLocker journey and the privacy notice are in Hindi; other pages and the hospital portal are English.
- **Children's ranges.** Results of children are shown without a reference range; paediatric ranges are not built in.
- **Legal review.**'''),
])

edit("dev/share_README.md", [
    ('''It also speaks the health data standards: LOINC test codes, WHO ICD-10 diagnoses and FHIR R4 files (download and import), ready for India's ABDM.''',
     '''It also speaks the health data standards: LOINC test codes, WHO ICD-10 diagnoses and FHIR R4 files (download and import), ready for India's ABDM.
Version 5.0 adds family profiles and children's lockers, private records, share links for a doctor or carer, an encrypted document vault,
phone health app import, a medicine chart, anonymised statistics, a pilot kit (`HealthPortfolio/pilot/`) and Hindi (हिन्दी).'''),
])
print("SECURITY.md and README updated")
