"""For the grievance officer: list and answer grievances (DPDP Act; version 4.1).

    python grievances.py list            open grievances, oldest first, with their reply-by date
    python grievances.py list --all      answered ones too
    python grievances.py show G-XXXXXXXX
    python grievances.py reply G-XXXXXXXX "Your answer, in plain words."

The person sees the answer on their "Your data rights" page, and gets an email if they have a
confirmed address. The law gives at most 90 days to answer; answer much sooner when you can.
"""
import sys
from datetime import date, datetime

try:
    import config  # noqa: F401  your own settings, on your computer
except ImportError:  # on a host there is no config.py: settings come from environment variables
    import config_env
    sys.modules["config"] = config_env

import mailer  # noqa: E402
import privacy as P  # noqa: E402
from app import app  # noqa: E402
from db import commit, execute, query, query_one  # noqa: E402
from fieldcrypt import enc  # noqa: E402


def find(ref):
    return query_one("""SELECT g.*, u.username, u.name, u.email, u.email_verified FROM grievances g
                        LEFT JOIN users u ON u.user_id = g.user_id WHERE g.ref = %s""", ((ref or "").strip().upper(),))


def main(argv):
    if not argv or argv[0] not in ("list", "show", "reply"):
        print(__doc__)
        return 2
    with app.app_context():
        if argv[0] == "list":
            rows = query("""SELECT g.ref, g.category, g.status, g.created_at, u.username FROM grievances g
                            LEFT JOIN users u ON u.user_id = g.user_id
                            {} ORDER BY g.created_at""".format("" if "--all" in argv else "WHERE g.status = 'OPEN'"))
            if not rows:
                print("No open grievances." if "--all" not in argv else "No grievances.")
            for r in rows:
                due = P.reply_due(r["created_at"])
                late = " LATE" if r["status"] == "OPEN" and due < date.today() else ""
                print(f"{r['ref']}  {r['status']:<8} {r['created_at']:%d %b %Y}  reply by {due:%d %b %Y}{late}  "
                      f"{r['username'] or '(account deleted)'}  {P.GRIEVANCE_CATEGORIES.get(r['category'], r['category'])}")
            return 0
        if len(argv) < 2:
            print(__doc__)
            return 2
        g = find(argv[1])
        if not g:
            print(f"No grievance {argv[1]!r}.")
            return 1
        if argv[0] == "show":
            print(f"{g['ref']} from {g['username'] or '(account deleted)'} on {g['created_at']:%d %b %Y %H:%M}, "
                  f"{P.GRIEVANCE_CATEGORIES.get(g['category'], g['category'])}, {g['status']}")
            print("\n" + g["text"] + "\n")
            if g["reply"]:
                print(f"Answered {g['answered_at']:%d %b %Y}:\n{g['reply']}")
            return 0
        text = " ".join(argv[2:]).strip()
        if len(text) < 10:
            print('Write the answer after the reference, in quotes: python grievances.py reply G-XXXXXXXX "..."')
            return 2
        execute("UPDATE grievances SET reply = %s, status = 'ANSWERED', answered_at = %s WHERE grievance_id = %s",
                (enc(text[:4000]), datetime.now().replace(microsecond=0), g["grievance_id"]))
        commit()
        if g["email"] and g["email_verified"]:
            try:
                mailer.send(g["email"], f"Answer to your grievance {g['ref']}",
                            f"Hello {g['name'].split(' ')[0]},\n\nYour grievance {g['ref']} has been answered. Read the answer "
                            "on the \"Your data rights\" page of Health Portfolio.\n\nIf you are not satisfied with it, you "
                            "can complain to the Data Protection Board of India.\n")
            except OSError as e:
                print("Saved, but the email could not be sent:", e)
        print(f"Answer saved for {g['ref']}. The person sees it on their Your data rights page.")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
