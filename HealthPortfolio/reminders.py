"""What a reminder email says, and when one is sent. No Flask, no database (see tests/test_reminders.py).

Privacy rule: an email is not a safe place for health details (it can be read on a shared phone, a work
computer or by the mail provider), so a reminder only says HOW MANY things need attention, never which
tests, results, screenings or medicines. The details are behind the login.
"""
from datetime import datetime, timedelta

MIN_DAYS_BETWEEN = 7          # at most one reminder a week
MED_END_DAYS = 7              # mention medicine courses that end within a week


def digest(plan, meds, today):
    """Counts for one person. plan: items from logic.checkup_plan(); meds: current medicines (dicts)."""
    return {
        "overdue": sum(1 for i in plan if i["state"] == "overdue"),
        "soon": sum(1 for i in plan if i["state"] == "soon"),
        "missing": sum(1 for i in plan if i["state"] == "missing"),
        "meds_ending": sum(1 for m in meds if m.get("end_date") and today < m["end_date"] <= today + timedelta(days=MED_END_DAYS)),
    }


def worth_sending(d, last_sent, now):
    """Send only when something is overdue, due soon or ending, and not more than once a week.
    Checks that only have no record yet do not trigger an email on their own (that would nag every week)."""
    if not (d["overdue"] or d["soon"] or d["meds_ending"]):
        return False
    return last_sent is None or now - last_sent >= timedelta(days=MIN_DAYS_BETWEEN)


def _n(n, one, many):
    return f"{n} {one if n == 1 else many}"


def compose(first_name, d, app_url, stop_url):
    """(subject, plain-text body)."""
    lines = []
    if d["overdue"]:
        lines.append(f"- {_n(d['overdue'], 'check-up is', 'check-ups are')} overdue")
    if d["soon"]:
        lines.append(f"- {_n(d['soon'], 'check-up is', 'check-ups are')} due in the next two months")
    if d["meds_ending"]:
        lines.append(f"- {_n(d['meds_ending'], 'medicine course ends', 'medicine courses end')} within a week")
    if d["missing"]:
        lines.append(f"- {_n(d['missing'], 'recommended check has', 'recommended checks have')} no record yet")
    total = d["overdue"] + d["soon"] + d["meds_ending"]
    subject = f"MediLocker: {_n(total, 'thing needs', 'things need')} your attention"
    body = "\n".join([
        f"Hello {first_name},",
        "",
        "Your MediLocker has a few things for you:",
        "",
        *lines,
        "",
        f"Log in to see which ones: {app_url}/checkups",
        "",
        "For your privacy this email never names your tests, results or medicines.",
        "",
        f"You get at most one of these a week. To stop them: {stop_url}",
        "",
        "MediLocker gives general information, not medical advice.",
    ])
    return subject, body


def verification_email(first_name, link):
    return ("Confirm your email for MediLocker",
            "\n".join([f"Hello {first_name},", "",
                       "Please confirm that this is your email address for MediLocker reminders:", "",
                       link, "",
                       "The link works for 3 days. If you did not ask for this, ignore this email: nothing will be sent to you.",
                       ""]))


def now():
    return datetime.now().replace(microsecond=0)
