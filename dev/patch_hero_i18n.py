"""Make the Today hero sentences translatable (design 6.0) and add their Hindi text."""
import io, os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "HealthPortfolio")

def patch(rel, pairs):
    p = os.path.join(ROOT, rel)
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)

patch("templates/dashboard.html", [
    ('text-anchor="middle">in range</text>', 'text-anchor="middle">{{ _(\'in range\') }}</text>'),
    ("""      <h2>{{ ring.off }} result{{ 's need' if ring.off != 1 else ' needs' }} a look</h2>
      <p>{{ ring.in_range }} of your {{ tests_tracked }} latest results are in range{% if borderline %}, {{ borderline }} borderline{% endif %}.
        The ones to look at are just below.</p>""",
     """      <h2>{{ (_('{n} results need a look') if ring.off != 1 else _('1 result needs a look')).format(n=ring.off) }}</h2>
      <p>{% if borderline %}{{ _('{a} of your {t} latest results are in range, {b} borderline.').format(a=ring.in_range, t=tests_tracked, b=borderline) }}
        {%- else %}{{ _('{a} of your {t} latest results are in range.').format(a=ring.in_range, t=tests_tracked) }}{% endif %}
        {{ _('The ones to look at are just below.') }}</p>"""),
    ("""      <h2>All {{ tests_tracked }} latest results are in range</h2>
      <p>Nothing needs your attention. Keep adding new reports as you get them.</p>""",
     """      <h2>{{ _('All {t} latest results are in range').format(t=tests_tracked) }}</h2>
      <p>{{ _('Nothing needs your attention. Keep adding new reports as you get them.') }}</p>"""),
    ("""<p class="small">Newest result: {{ last_result|ago }} · {{ total_records }} result{{ 's' if total_records != 1 }} saved</p>""",
     """<p class="small">{{ (_('Newest result: {ago} · {n} results saved') if total_records != 1 else _('Newest result: {ago} · 1 result saved')).format(ago=_(last_result|ago), n=total_records) }}</p>"""),
    ("<small>All tests from one report</small>", "<small>{{ _('All tests from one report') }}</small>"),
])

for a, b in [("<small>From a PDF or FHIR file</small>", "<small>{{ _('From a PDF or FHIR file') }}</small>"),
             ("<small>Like blood pressure 120/80</small>", "<small>{{ _('Like blood pressure 120/80') }}</small>"),
             ("<small>Sleep, steps, weight</small>", "<small>{{ _('Sleep, steps, weight') }}</small>")]:
    patch("templates/dashboard.html", [(a, b)])

patch("i18n.py", [(
    '    "Consent, download, delete, complain": "सहमति, डाउनलोड, हटाना, शिकायत",\n}',
    '''    "Consent, download, delete, complain": "सहमति, डाउनलोड, हटाना, शिकायत",
    # Today hero (placeholders in braces are filled in after translation)
    "in range": "सीमा में", "today": "आज", "yesterday": "कल",
    "{n} results need a look": "{n} नतीजों पर ध्यान दें", "1 result needs a look": "1 नतीजे पर ध्यान दें",
    "{a} of your {t} latest results are in range.": "आपके {t} सबसे नए नतीजों में से {a} सीमा में हैं।",
    "{a} of your {t} latest results are in range, {b} borderline.":
        "आपके {t} सबसे नए नतीजों में से {a} सीमा में हैं, {b} सीमा के पास हैं।",
    "The ones to look at are just below.": "जिन पर ध्यान देना है, वे ठीक नीचे हैं।",
    "All {t} latest results are in range": "सभी {t} सबसे नए नतीजे सीमा में हैं",
    "Nothing needs your attention. Keep adding new reports as you get them.":
        "अभी किसी बात पर ध्यान देने की ज़रूरत नहीं। नई रिपोर्ट मिलते ही जोड़ते रहें।",
    "Newest result: {ago} · {n} results saved": "सबसे नया नतीजा: {ago} · {n} नतीजे सहेजे गए",
    "Newest result: {ago} · 1 result saved": "सबसे नया नतीजा: {ago} · 1 नतीजा सहेजा गया",
    "All tests from one report": "एक रिपोर्ट की सभी जाँचें", "From a PDF or FHIR file": "PDF या FHIR फ़ाइल से",
    "Like blood pressure 120/80": "जैसे ब्लड प्रेशर 120/80", "Sleep, steps, weight": "नींद, कदम, वज़न",
}''')])
print("patched")
