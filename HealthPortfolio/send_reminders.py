"""Send the weekly reminder emails. Run it once a day; it decides who gets one.

    python send_reminders.py               send to everyone who has something due (at most once a week each)
    python send_reminders.py --dry-run     write the emails into the outbox folder instead; changes nothing
    python send_reminders.py --user NAME   only this username
    python send_reminders.py --force       ignore the once-a-week limit (still only when something is due)

Only people who added an email in Profile, confirmed it with the emailed link, and ticked
"Email me reminders" are included. Schedule it with Windows Task Scheduler or cron on your
computer, or with the scheduled-job feature of your host (see section 4.6 of the guide).
"""
import argparse
import smtplib
import sys
from datetime import date

try:
    import config  # noqa: F401  your own settings, on your computer
except ImportError:  # on a host there is no config.py: settings come from environment variables
    import config_env
    sys.modules["config"] = config_env

import mailer  # noqa: E402
import reminders  # noqa: E402
from app import (app, current_medications, doctor_visits, stop_token, upcoming_visits,  # noqa: E402
                 user_records)
from logic import suggested_checkups  # noqa: E402
from db import commit, execute, query  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Send Health Portfolio reminder emails.")
    ap.add_argument("--dry-run", action="store_true", help="write emails to the outbox folder, change nothing")
    ap.add_argument("--user", help="only this username")
    ap.add_argument("--force", action="store_true", help="ignore the once-a-week limit")
    args = ap.parse_args(argv)

    app_url = mailer.setting("APP_URL", "http://127.0.0.1:5000").rstrip("/")
    counts = {"sent": 0, "saved": 0, "nothing due": 0, "too soon": 0, "failed": 0}
    today, now = date.today(), reminders.now()
    with app.app_context():
        people = query("""SELECT user_id, username, name, date_of_birth, gender, height_cm, weight_kg,
                                 smoking_status, email, last_reminder_at
                          FROM users
                          WHERE email IS NOT NULL AND email_verified = TRUE AND reminders_enabled = TRUE
                          ORDER BY user_id""")
        for u in people:
            if args.user and u["username"].lower() != args.user.lower():
                continue
            u["gender"] = (u["gender"] or "").upper()
            d = reminders.digest(upcoming_visits(doctor_visits(u["user_id"]), today), suggested_checkups(user_records(u)),
                                 current_medications(u["user_id"]), today)
            if not (d["visits"] or d["suggested"] or d["meds_ending"]):
                counts["nothing due"] += 1
                continue
            if not args.force and not reminders.worth_sending(d, u["last_reminder_at"], now):
                counts["too soon"] += 1
                continue
            subject, body = reminders.compose(u["name"].split(" ")[0], d, app_url,
                                              f"{app_url}/reminders/stop/{stop_token(u['user_id'])}")
            try:
                status, path = mailer.send(u["email"], subject, body, outbox=args.dry_run)
            except (OSError, smtplib.SMTPException) as e:
                counts["failed"] += 1
                print(f"FAILED {u['username']}: {type(e).__name__}: {e}", file=sys.stderr)
                continue
            counts[status] += 1
            print(f"{status:5} {u['username']}" + (f"  -> {path}" if path else ""))
            if not args.dry_run:
                execute("UPDATE users SET last_reminder_at = %s WHERE user_id = %s", (now, u["user_id"]))
                commit()
    print("Done:", ", ".join(f"{k} {v}" for k, v in counts.items() if v) or "no one has reminders switched on")
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
