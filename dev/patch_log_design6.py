"""Progress log entry for design 6.0."""
import io, os
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "PROGRESS_LOG.md")
s = io.open(p, encoding="utf-8").read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)
rep("## Current state (7 Dec 2026, version 5.0)", "## Current state (7 Dec 2026, version 5.0 with design 6.0)")
rep("| Version | 5.0: everything left in one plan (`PLAN_v5.md`),",
    "| Version | 5.0 with **design 6.0** (Apple-style redesign: sidebar on computers, tab bar on phones, Today screen, dark mode, line icons), everything left in one plan (`PLAN_v5.md`),")
rep("`dev/attack_suite.py`: 445 checks, 0 findings (SQLite; 439 on MySQL).",
    "`dev/attack_suite.py`: 446 checks, 0 findings (SQLite, design 6.0; 439 on MySQL for 5.0).")
rep("## Log\n\n", """## Log

### 7 Dec 2026: design 6.0, the Apple-style redesign (you asked: purpose, agency, responsibility, familiarity, flexibility, simplicity, craft, delight)
- New app shell in `base.html`: a grouped **sidebar** on computers (Today; Health; My record; MediLocker; Help; Family, you, Log out), a **tab bar** on phones (Today, Results, My record, MediLocker, More) and a new **More** page (`/more`, `more.html`) listing everything else with one-line explanations.
- **Today** (dashboard) rebuilt: greeting, a ring for "latest results in range" with one sentence on what to do, four large quick actions, Needs attention, Coming up, Today's medicines, lifestyle and stats.
- `static/css/style.css` rewritten (old copy not kept in the project): system font, large titles, one teal accent, grouped lists, segmented tabs, 44 px touch targets, light and dark mode, phone / tablet / computer layouts, short animations that switch off with "reduce motion". 31 line icons in `static/icons.svg` via an `icon()` helper (no inline code, so the CSP is unchanged).
- Hindi for the new navigation, the More page and the Today summary (the hero sentences now go through the translator with placeholders).
- Service worker cache renamed (`health-portfolio-v2`) so installed copies load the new look; `icons.svg` added to it.
- Checked in the browser pane: computer (1280), tablet (800) and phone (375) widths, light and dark, Hindi, a form page, MediLocker and the hospital log-in. Fixed on the way: phone quick actions were one long column (now 2 x 2), the ring sat above its text on phones.
- Tests: 121 unit, 527 scenario (SQLite), 446 attack checks with 0 findings. One scenario check now unescapes the page first (the translated "Today's medicines" heading writes the apostrophe as `&#39;`). Not re-run on MySQL: this round changed only pages, styles and one route.
- Scripts: `dev/patch_hero_i18n.py`, `dev/patch_docs_design6.py`, `dev/patch_log_design6.py`. Guide (new "Design 6.0" section, `more.html`, `icons.svg`) and zip rebuilt.

""")
io.open(p, "w", encoding="utf-8").write(s)
print("log updated")
