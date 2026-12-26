"""For the person who runs the app: encryption at rest (version 4.1).

    python encrypt_data.py --new-key     print a fresh data key to put in config.py (touches nothing)
    python encrypt_data.py --check       count the values that are still plain text (changes nothing)
    python encrypt_data.py               encrypt them

Run the plain command once on a database that still has plain text. It is safe to run again:
values that are already encrypted with the current key are left alone.

Changing keys: add the new key to DATA_KEYS (for example "k2"), set DATA_KEY_ID = "k2", run
this command (everything is re-encrypted with k2), check with --check, and only then remove
k1 from DATA_KEYS. Keep a copy of every key you still need, apart from the database.
"""
import sys

import fieldcrypt

if __name__ == "__main__" and "--new-key" in sys.argv:
    print(fieldcrypt.new_key())
    print("Put it in config.py:  DATA_KEYS = {\"k1\": \"...\"}  and keep a copy somewhere safe.", file=sys.stderr)
    sys.exit(0)

try:
    import config  # noqa: F401  your own settings, on your computer
except ImportError:  # on a host there is no config.py: settings come from environment variables
    import config_env
    sys.modules["config"] = config_env

from app import app  # noqa: E402
from db import commit, execute, query  # noqa: E402

BATCH = 500


def plan(ring):
    """(table, column, rows needing work) for every encrypted column, without changing anything."""
    out = []
    for table, columns in fieldcrypt.ENCRYPTED.items():
        pk = fieldcrypt.PRIMARY_KEYS[table]
        for col in columns:
            # read the raw stored text: query() would decrypt it
            rows = raw_rows(f"SELECT {pk} AS id, {col} AS v FROM {table} WHERE {col} IS NOT NULL AND {col} <> ''")
            out.append((table, col, [r for r in rows if ring.needs_work(r["v"])]))
    return out


def raw_rows(sql, args=()):
    from db import get_db
    cur = get_db().cursor(dictionary=True)
    try:
        cur.execute(sql, args)
        return cur.fetchall()
    finally:
        cur.close()


def missing_fingerprints():
    return query("SELECT allergy_id, substance FROM allergies WHERE substance_key IS NULL OR substance_key = ''")


def main(argv):
    ring = fieldcrypt.ring()
    check = "--check" in argv
    with app.app_context():
        total = 0
        for table, col, rows in plan(ring):
            if rows:
                print(f"  {table}.{col}: {len(rows)} value(s) {'to encrypt' if check else 'encrypted'}")
            total += len(rows)
            if not check:
                for i, r in enumerate(rows, 1):
                    execute(f"UPDATE {table} SET {col} = %s WHERE {fieldcrypt.PRIMARY_KEYS[table]} = %s",
                            (ring.rotate(r["v"]), r["id"]))
                    if i % BATCH == 0:
                        commit()
                commit()
        # allergies: the fingerprints that let the database refuse duplicates
        fp = missing_fingerprints() if check else query("SELECT allergy_id, substance FROM allergies")
        if not check:
            for r in fp:
                execute("UPDATE allergies SET substance_key = %s WHERE allergy_id = %s",
                        (ring.blind(r["substance"]), r["allergy_id"]))
            commit()
        elif fp:
            print(f"  allergies.substance_key: {len(fp)} fingerprint(s) missing")
        if check:
            left = total + len(fp)
            print(f"{left} value(s) still need encrypting (key {ring.current})." if left
                  else f"All sensitive text is encrypted with key {ring.current}.")
            return 1 if left else 0
        print(f"Done: {total} value(s) encrypted with key {ring.current}; allergy fingerprints refreshed.")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
