"""Runs .sql files through mysql.exe with the password from HealthPortfolio/config.py (passed via MYSQL_PWD,
so it never appears on the command line).

    python dev/run_sql.py sql/01_schema.sql sql/02_reference_data.sql      paths relative to HealthPortfolio/
    $env:TARGET_DB="healthcare_test"; python dev/run_sql.py sql/01_schema.sql   same scripts, other database name
    python dev/run_sql.py --raw dev/drop_test.sql                         a path relative to the project root
"""
import os, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
project = os.path.join(root, "HealthPortfolio")
sys.path.insert(0, project)
import config  # noqa: E402

args = sys.argv[1:]
base = project
if args and args[0] == "--raw":
    base, args = root, args[1:]

MYSQL = r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
env = dict(os.environ, MYSQL_PWD=config.DB_PASSWORD)
target = os.environ.get("TARGET_DB")  # run the scripts against another database name
for rel in args:
    data = open(os.path.join(base, rel), "rb").read()
    if target:
        data = (data.replace(b"DATABASE IF NOT EXISTS healthcare", b"DATABASE IF NOT EXISTS " + target.encode())
                    .replace(b"USE healthcare;", b"USE " + target.encode() + b";"))
    r = subprocess.run([MYSQL, "-u", config.DB_USER, "-h", "127.0.0.1", "-P", str(config.DB_PORT),
                        "--default-character-set=utf8mb4", "--table"],
                       input=data, capture_output=True, env=env)
    print(f"===== {rel}  (exit {r.returncode})")
    print(r.stdout.decode("utf-8", "replace")[-2500:])
    if r.stderr:
        print("STDERR:", r.stderr.decode("utf-8", "replace"))
    if r.returncode:
        sys.exit(r.returncode)
