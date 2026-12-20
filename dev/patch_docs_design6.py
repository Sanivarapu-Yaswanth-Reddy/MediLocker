"""Design 6.0 (the Apple-style redesign): service-worker cache, guide order and guide text."""
import io, os
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "HealthPortfolio")

def patch(path, pairs):
    s = io.open(path, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (path, a[:70])
        s = s.replace(a, b)
    io.open(path, "w", encoding="utf-8").write(s)

patch(os.path.join(APP, "static/js/sw.js"), [
    ('var CACHE = "health-portfolio-v1";', 'var CACHE = "health-portfolio-v2";   // v2: design 6.0'),
    ('"/static/favicon.svg",\n', '"/static/favicon.svg", "/static/icons.svg",\n'),
])

patch(os.path.join(HERE, "build_guide.py"), [
    ('"forgot_password.html", "dashboard.html",', '"forgot_password.html", "dashboard.html", "more.html",'),
])

DESIGN = '''### Design 6.0 (latest): a calmer, clearer app

You asked for the best possible interface, built on Apple's design principles: purpose, agency, responsibility, familiarity,
flexibility, simplicity, craft and delight. Every page was restyled; nothing the app does was taken away.

- **Familiar navigation.** On a computer a **sidebar** groups everything (Today; Health; My record; MediLocker; Help) with your
  name, Family and Log out at the bottom. On a phone a **tab bar** at the bottom holds the five things used most (Today, Results,
  My record, MediLocker, More), like the apps people already know. **More** (`/more`, `templates/more.html`) is a grouped list of
  everything else, each row with a one-line explanation.
- **Purpose: "Today" first.** The dashboard opens with a greeting, a **ring** showing how many of your latest results are in range,
  and one sentence saying what to do next. Four large buttons cover the common jobs (add a lab report, read a report, add one result,
  log today), then *Needs attention*, *Coming up* and *Today's medicines*.
- **Simplicity.** One accent colour (teal), the system font, large titles, white cards on a soft grey background, segmented
  controls for tabs, grouped lists with chevrons. Buttons and fields are at least 44 px tall so they are easy to tap.
- **Responsibility and agency.** Status is never shown by colour alone (each badge has a word), privacy notes sit next to the
  choices they describe, delete buttons are red and ask first, and the person always sees whose record is open.
- **Flexibility.** Light and dark mode follow the phone or computer setting; layouts for phone, tablet and computer; text grows with
  the browser's font size; Hindi labels for the new navigation and the Today summary.
- **Craft and delight.** A set of 31 line icons (`static/icons.svg`, used through `<use href>` so the Content-Security-Policy still
  blocks inline code), short, quiet animations (cards rise in, the ring fills, a tick pops), all switched off for people who ask
  their device to reduce motion.
- New: `templates/more.html`, `static/icons.svg`, an `icon()` template helper and the `/more` page in `app.py`. The style sheet was
  rewritten (`static/css/style.css`); the service worker cache was renamed so installed copies pick up the new look.
- Tests: 121 unit tests, 527 scenario checks, 446 attack checks (the new page is tried automatically) with no findings.

### Version 5.0: everything left, in one plan
'''
patch(os.path.join(HERE, "guide_template.md"), [
    ("# Health Portfolio App: Complete Project Reference (version 5.0: MediLocker, family, documents, pilot)",
     "# Health Portfolio App: Complete Project Reference (version 5.0 with design 6.0: MediLocker, family, documents, pilot)"),
    ("### Version 5.0 (latest): everything left, in one plan\n", DESIGN),
    ("│   ├── dashboard.html  health_data.html", "│   ├── dashboard.html  more.html  health_data.html"),
    ("│   └── favicon.svg\n└── tests/", "│   ├── icons.svg (the line icons, design 6.0)\n│   └── favicon.svg\n└── tests/"),
    ("All colours are variables at the top, with a dark-mode set under `prefers-color-scheme: dark`.",
     "Design 6.0. All colours, sizes and corner radii are variables at the top, with a dark-mode set under "
     "`prefers-color-scheme: dark`. The sections follow the page: app shell (sidebar, top bar, tab bar), Today, lists, forms, "
     "buttons, tables, MediLocker, the hospital portal, motion and print."),
    ("### 8.4 `static/favicon.svg`\n\n@@FILE static/favicon.svg xml@@\n",
     "### 8.4 `static/favicon.svg`\n\n@@FILE static/favicon.svg xml@@\n\n"
     "### 8.5 `static/icons.svg` (design 6.0)\n\n"
     "One file of line icons. A page shows one with `{{ icon('today') }}`, which writes `<svg><use href=\"/static/icons.svg#today\"></svg>`; "
     "the icon takes the colour of the text around it.\n\n@@FILE static/icons.svg xml@@\n"),
])
print("patched")
