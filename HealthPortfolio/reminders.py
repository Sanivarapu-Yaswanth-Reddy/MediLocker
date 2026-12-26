"""What a reminder email says, and when one is sent. No Flask, no database (see tests/test_reminders.py).

Privacy rule: an email is not a safe place for health details (it can be read on a shared phone, a work
computer or by the mail provider), so a reminder only says HOW MANY things need attention, never which
tests, results, doctors or medicines. The details are behind the login.
"""
from datetime import datetime, timedelta

MIN_DAYS_BETWEEN = 7          # at most one reminder a week
MED_END_DAYS = 7              # mention medicine courses that end within a week
VISIT_DAYS = 7                # and doctor visits in the next week


def digest(visits, suggestions, meds, today):
    """Counts for one person. visits: upcoming doctor visits (dicts with "when"); suggestions: from
    logic.suggested_checkups(); meds: current medicines (dicts)."""
    return {
        "visits": sum(1 for v in visits if today <= v["when"] <= today + timedelta(days=VISIT_DAYS)),
        "suggested": len(suggestions),
        "meds_ending": sum(1 for m in meds if m.get("end_date") and today < m["end_date"] <= today + timedelta(days=MED_END_DAYS)),
    }


def worth_sending(d, last_sent, now):
    """Send only when a visit is close, a check-up is suggested or a medicine course ends, and not
    more than once a week."""
    if not (d["visits"] or d["suggested"] or d["meds_ending"]):
        return False
    return last_sent is None or now - last_sent >= timedelta(days=MIN_DAYS_BETWEEN)


def _n(n, one, many):
    return f"{n} {one if n == 1 else many}"


def compose(first_name, d, app_url, stop_url):
    """(subject, plain-text body)."""
    lines = []
    if d["visits"]:
        lines.append(f"- {_n(d['visits'], 'doctor visit is', 'doctor visits are')} in the next week")
    if d["suggested"]:
        lines.append(f"- {_n(d['suggested'], 'check-up is', 'check-ups are')} suggested by your results")
    if d["meds_ending"]:
        lines.append(f"- {_n(d['meds_ending'], 'medicine course ends', 'medicine courses end')} within a week")
    total = d["visits"] + d["suggested"] + d["meds_ending"]
    subject = f"Health Portfolio: {_n(total, 'thing needs', 'things need')} your attention"
    body = "\n".join([
        f"Hello {first_name},",
        "",
        "Your Health Portfolio has a few things for you:",
        "",
        *lines,
        "",
        f"Log in to see which ones: {app_url}/checkups",
        "",
        "For your privacy this email never names your tests, results, doctors or medicines.",
        "",
        f"You get at most one of these a week. To stop them: {stop_url}",
        "",
        "Health Portfolio gives general information, not medical advice.",
    ])
    return subject, body


def verification_email(first_name, link):
    return ("Confirm your email for Health Portfolio",
            "\n".join([f"Hello {first_name},", "",
                       "Please confirm that this is your email address for Health Portfolio reminders:", "",
                       link, "",
                       "The link works for 3 days. If you did not ask for this, ignore this email: nothing will be sent to you.",
                       ""]))


def now():
    return datetime.now().replace(microsecond=0)
