"""Delete records that are kept only for a limited time (version 4.1). Safe to run every day,
for example from the same scheduler as send_reminders.py.

    python purge_old_logs.py              delete what is past its keeping period
    python purge_old_logs.py --dry-run    only count

What it deletes:
  - per-address sign-in limits and session records older than two days
  - emailed sign-in codes that have expired
"""
import sys
from datetime import datetime

try:
    import config  # noqa: F401  your own settings, on your computer
except ImportError:  # on a host there is no config.py: settings come from environment variables
    import config_env
    sys.modules["config"] = config_env

import privacy as P  # noqa: E402
from app import app  # noqa: E402
from db import commit, execute, query_one  # noqa: E402

JOBS = (
    ("sign-in limit records", "rate_events", "at", P.SHORT_RETENTION_DAYS),
    ("signed-in sessions (long logged out by the idle timer)", "user_sessions", "created_at", P.SHORT_RETENTION_DAYS),
)


def main(argv):
    dry = "--dry-run" in argv
    now = datetime.now().replace(microsecond=0)
    with app.app_context():
        for label, table, col, days in JOBS:
            cutoff = P.retention_cutoff(now, days)
            n = query_one(f"SELECT COUNT(*) AS n FROM {table} WHERE {col} < %s", (cutoff,))["n"]
            if n and not dry:
                execute(f"DELETE FROM {table} WHERE {col} < %s", (cutoff,))
            print(f"{label}: {n} {'to delete' if dry else 'deleted'} (older than {days} days)")
        n = query_one("SELECT COUNT(*) AS n FROM users WHERE login_code_expires < %s", (now,))["n"]
        if n and not dry:
            execute("UPDATE users SET login_code_hash = NULL, login_code_expires = NULL WHERE login_code_expires < %s", (now,))
        print(f"expired emailed sign-in codes: {n} {'to clear' if dry else 'cleared'}")
        commit()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
