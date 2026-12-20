"""Docs after the design 6.0 review: checklist rows, design section, progress log."""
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
    ("| Lab report | Type a value, then click Dashboard | Browser asks whether to leave the page |",
     "| Lab report | Type a value, then click Today | Browser asks whether to leave the page |"),
    ("| Mobile | Narrow the browser | Menu scrolls sideways, forms become one column |",
     "| Mobile | Narrow the browser below 1024 px | The sidebar turns into a tab bar at the bottom (Today, Results, My record, MediLocker, More); forms become one column; nothing scrolls sideways except wide tables |\n"
     "| Design 6.0 | Open More on a phone | Grouped list of everything else, each row with a one-line explanation |\n"
     "| Design 6.0 | Switch the computer or phone to dark mode | Dark backgrounds; coloured badges and icons stay readable |\n"
     "| Design 6.0 | Press Tab on any page | A blue ring shows where you are; \"Skip to content\" appears first |\n"
     "| Design 6.0 | Hospital portal on a phone | Brand, Two-step and Log out on one line, the menu on a scrolling row below |"),
    ("- New: `templates/more.html`, `static/icons.svg`, an `icon()` template helper and the `/more` page in `app.py`.",
     "- Checked afterwards, page by page (`dev/page_audit.py` opens all 199 pages a patient, guest and hospital staff can reach and checks\n"
     "  the HTML; `dev/contrast_check.py` checks every colour pair against WCAG AA). Fixed: a long button and the doctor report table were\n"
     "  wider than a phone, the hospital header did not fit a phone, narrow table columns, white text on the light dark-mode colours\n"
     "  (alert counts, red buttons, icon squares; now a `--on-tint` colour), the grey \"no range\" badge, the focus ring changing a\n"
     "  button's shape, the tiny \"in range\" text in the ring, Doctor report missing from the sidebar, and the app icons, favicon and\n"
     "  install colours still in the old teal.\n"
     "- New: `templates/more.html`, `static/icons.svg`, an `icon()` template helper and the `/more` page in `app.py`."),
    ("- Tests: 121 unit tests, 527 scenario checks, 446 attack checks (the new page is tried automatically) with no findings.",
     "- Tests: 121 unit tests, 527 scenario checks and 446 attack checks (the new page is tried automatically) with no findings on SQLite;\n"
     "  527 scenario and 440 attack checks on MySQL 8."),
])

log = os.path.join(ROOT, "PROGRESS_LOG.md")
patch(log, [
    ("`dev/attack_suite.py`: 446 checks, 0 findings (SQLite, design 6.0; 439 on MySQL for 5.0).",
     "`dev/attack_suite.py`: 446 checks, 0 findings (SQLite; 440 on MySQL, design 6.0)."),
    ("527 / 527 pass on SQLite (`dev/e2e.py`) and on a throwaway MySQL 8 database (7 Dec)",
     "527 / 527 pass on SQLite (`dev/e2e.py`) and on a throwaway MySQL 8 database (7 Dec, re-run after design 6.0)"),
    ("## Log\n\n", """## Log

### 7 Dec 2026: design 6.0 review (you asked: go through all the work and check for discrepancies or missed errors)
- New checking tools: `dev/audit_ui.py` (classes and icons used vs defined), `dev/page_audit.py` (opens all 199 pages for patients, a guardian, guests and three staff roles, in English and Hindi; checks server errors, tag balance, duplicate ids, labels, empty buttons, undefined template values, broken links, menu highlight), `dev/contrast_check.py` (WCAG AA for every colour pair, light and dark).
- Found and fixed:
  - Phone width: the long "Download conditions, allergies and medicines (CSV)" button made Profile scroll sideways; the Doctor report table (and the check-up "Values used" table) had no scroll box; the Family "delete profile" password box was squeezed. Buttons now wrap on phones; table cells keep a readable minimum width and the table scrolls inside its box.
  - Hospital portal on phones: the header overflowed (page 484 px wide on a 375 px phone) and the staff name wrapped one word per line. Now the menu sits on its own scrolling row, the name is in the avatar's tooltip, and "Two-step sign-in" shortens to "Two-step".
  - Contrast: in dark mode, white text on the light red / green / orange / blue fills (alert counts, red Delete buttons, the More page icon squares) was 1.8-2.8 : 1. New `--on-tint` colour (white in light mode, near-black in dark) fixes all of them. The grey "no range" badge was 4.44 : 1 in light mode (now 5.4).
  - The focus ring changed a button's corner radius while focused and was drawn at 70 % strength: now solid, shape unchanged.
  - The "in range" label inside the ring was about 6.5 px on phones: now about 10-12 px.
  - Doctor report was missing from the sidebar on computers (now under My record); the alert count and the flash "Dismiss" labels for screen readers were English only.
  - The app icons, favicon and install colours still used the old teal (#0f766e) and grey: now the design 6.0 tint (#0b7a6f) and background; icons redrawn with `dev/make_icons.py`.
- Checked and fine: no styles lost in the rewrite (only one old class, now styled under a new name), all 25 icon names used exist, every translated label has Hindi, the unsaved-changes warning still works with the new menus, no inline styles or scripts (CSP unchanged).
- Not fixable by audit alone: keyboard focus could not be pressed in the browser pane (the rule itself was checked); privacy, leaflet and the phone-only More page have no highlighted sidebar item, on purpose.
- Tests: 121 unit, 527 scenario and 446 attack checks (SQLite); 527 scenario and 440 attack checks on a throwaway MySQL 8 database (dropped afterwards). Guide (review notes, new checklist rows) and zip rebuilt.
- Scripts: `dev/patch_review_design6.py`, `dev/patch_docs_review6.py`.

"""),
])
print("docs patched")
