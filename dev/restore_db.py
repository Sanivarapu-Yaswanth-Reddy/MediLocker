"""Restore an encrypted backup made by dev/backup_db.py (version 4.1).

    python dev/restore_db.py FILE.sql.enc --check                  decrypt in memory and show what is inside
    python dev/restore_db.py FILE.sql.enc --into healthcare_test   restore into another database (safe to try)
    python dev/restore_db.py FILE.sql.enc --into healthcare --overwrite-live
                                                                   replace your real database (only after a disaster)

The decrypted SQL goes straight into mysql.exe; it is never written to the disk.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backup_db as B  # noqa: E402
from cryptography.exceptions import InvalidTag  # noqa: E402

NAME_RE = re.compile(r"[A-Za-z0-9_]{1,64}\Z")


def summary(sql):
    tables = re.findall(rb"CREATE TABLE `([^`]+)`", sql)
    inserts = len(re.findall(rb"^INSERT INTO", sql, re.M))
    return f"{len(tables)} tables, {inserts} INSERT statements, {len(sql) // 1024} KB of SQL"


def retarget(sql, source, target):
    """Point the dump's CREATE DATABASE / USE lines at another database name."""
    s, t = source.encode(), target.encode()
    sql = sql.replace(b"CREATE DATABASE /*!32312 IF NOT EXISTS*/ `" + s + b"`", b"CREATE DATABASE /*!32312 IF NOT EXISTS*/ `" + t + b"`")
    return sql.replace(b"USE `" + s + b"`;", b"USE `" + t + b"`;")


def main(argv):
    if not argv or not argv[0].endswith(".enc"):
        print(__doc__)
        return 2
    config = B.load_config()
    try:
        sql, header = B.open_sealed(open(argv[0], "rb").read(), config)
    except InvalidTag:
        sys.exit("Can't decrypt: wrong passphrase or data key, or the file was changed or damaged.")
    m = re.search(rb"USE `([^`]+)`;", sql)
    source = m.group(1).decode() if m else config.DB_NAME
    print(f"Decrypted ({header['method']}, made {header.get('created', '?')}): database `{source}`, {summary(sql)}.")
    if "--check" in argv:
        return 0
    if "--into" not in argv:
        print("Add --check to only look, or --into DATABASE to restore.")
        return 2
    target = argv[argv.index("--into") + 1]
    if not NAME_RE.match(target):
        sys.exit("Database names: letters, digits and _ only.")
    if target == config.DB_NAME and "--overwrite-live" not in argv:
        sys.exit(f"`{target}` is your live database. Add --overwrite-live if you really mean to replace it.")
    env = dict(os.environ, MYSQL_PWD=config.DB_PASSWORD)
    r = subprocess.run([B.tool("mysql"), "-u", config.DB_USER, "-h", "127.0.0.1", "-P", str(config.DB_PORT),
                        "--default-character-set=utf8mb4"], input=retarget(sql, source, target), env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit("mysql failed: " + r.stderr.decode(errors="replace").strip())
    print(f"Restored into `{target}`.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
