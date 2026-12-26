"""Test harness: runs the real app with SQLite standing in for MySQL.
A developer tool, not part of the app (it is not in the shared zip). The SQLite code itself is in
HealthPortfolio/sqlite_demo.py, which the free online demo uses too.

    python dev/run_sqlite.py HealthPortfolio some.db           load the app on a SQLite file
    python dev/run_sqlite.py HealthPortfolio some.db serve     ...and serve it on port 5001

A missing database file is created, filled with the reference data and seeded with the demo users."""
import os, sys

PROJECT = os.path.abspath(sys.argv[1])
DBFILE = os.path.abspath(sys.argv[2])
sys.path.insert(0, PROJECT)
os.chdir(PROJECT)
os.environ["FLASK_DEBUG"] = "1"

import sqlite_demo  # noqa: E402

fresh = sqlite_demo.install(DBFILE)

from app import app  # noqa: E402

if fresh:
    sqlite_demo.seed()

if len(sys.argv) > 3 and sys.argv[3] == "serve":
    app.run(port=int(os.environ.get("PORT", "5001")), debug=False, use_reloader=False)
