"""Docs after the doctor report was removed (8 Dec 2026): guide notes and the progress log."""
import io, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")


def patch(path, pairs):
    s = io.open(path, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70])
        s = s.replace(a, b)
    io.open(path, "w", encoding="utf-8").write(s)


patch(os.path.join(HERE, "guide_template.md"), [
    ("### Design 6.0 (latest): a calmer, clearer app\n",
     "### 8 Dec 2026: the doctor report was removed\n\n"
     "You asked to take the printable **Doctor report** (`/report`) out of the app and keep sharing and MediLocker. The page, its\n"
     "template, its styles and every link to it (sidebar, Today, More, My record, Profile) are gone; `/report` now answers 404.\n"
     "To show a doctor your record, use a **share link** (Share with a doctor) or approve the hospital's **MediLocker** request.\n"
     "Mentions of the report further down describe earlier versions.\n\n"
     "### Design 6.0: a calmer, clearer app\n"),
    ("| Doctor report | One printable page with allergies, conditions, current medicines, out-of-range results (with their band), latest results, heart risk and lifestyle averages. |\n",
     ""),
    ("profile.html  report.html", "profile.html"),
    ('| My record | Add a medicine, then "Stopped today" | It leaves "Taking now" and the doctor report, but stays in the table |',
     '| My record | Add a medicine, then "Stopped today" | It leaves "Taking now", but stays in the table |'),
])

patch(os.path.join(ROOT, "PROGRESS_LOG.md"), [
    ("## Log\n",
     "## Log\n\n"
     "### 8 Dec 2026: doctor report removed (you asked: remove the doctor report, keep share and MediLocker)\n"
     "- `dev/remove_doctor_report.py`: the `/report` route and `templates/report.html` are gone, with the links in the sidebar, Today, More, My record and Profile, and the Hindi label. `dev/remove_doctor_report_css.py` removed its styles. Share links and MediLocker never used the report page and are unchanged. My record now says its entries shape the check-up plan and heart risk and are what hospitals see after a MediLocker approval.\n"
     "- Tests: 121 unit tests; 526 scenario checks (the report checks became: `/report` gives 404, My record shows the allergy and medicines, Check-ups shows the heart risk); 197 pages audited; 444 attack checks, 0 findings.\n"
     "- **Test fix, unrelated to the removal:** two scenario checks saved results \"2 days ago\" and \"3 days ago\". From today those days hold demo results (the demo dates move with the calendar), so the app asked \"replace it?\" and the checks failed. They now pick the nearest free day.\n"
     "- Your other session (\"Code refactoring for brevity\") was changing `app.py`, `documents.py`, `family.py`, `medilocker.py` and `sharing.py` in this folder at the same time, and running the scenario tests too (both runs shared one temporary database until mine used its own folder). So the live site got only the removal (`dev/server_remove_report.py`, tested on a copy of the 7 Dec zip), not the folder as a whole.\n"),
])
print("docs patched")
