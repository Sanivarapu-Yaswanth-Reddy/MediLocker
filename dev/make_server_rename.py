"""Prints a one-off script that makes the MediLocker rename (see rename_medilocker.py) on the PythonAnywhere copy,
with the Hindi written as \\u escapes so it can be typed into the web console.

    python dev/make_server_rename.py > rename_on_server.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rename_medilocker import SPECIAL  # noqa: E402

rules = SPECIAL + [("otpauth://totp/Health%20Portfolio%3Ademo_ravi?", "otpauth://totp/MediLocker%3Ademo_ravi?")]


def lit(s):
    return '"' + "".join(c if 32 <= ord(c) < 127 and c not in '"\\' else "\\u%04x" % ord(c) for c in s) + '"'


print("import os")
print('APP = os.path.expanduser("~/Health_Portfolio_App/HealthPortfolio")')
print('EXT = {".py", ".html", ".css", ".js", ".svg", ".md", ".yaml", ".txt", ".json"}')
print("SP = [" + ", ".join(f"({lit(a)}, {lit(b)})" for a, b in rules) + "]")
print("""n = 0
for d, ds, fs in os.walk(APP):
    ds[:] = [x for x in ds if x not in ("__pycache__", "outbox")]
    for f in fs:
        p = os.path.join(d, f)
        if os.path.splitext(f)[1] not in EXT:
            continue
        t = open(p, encoding="utf-8").read()
        u = t
        for a, b in SP:
            u = u.replace(a, b)
        u = u.replace("Health Portfolio", "MediLocker")
        if u != t:
            open(p, "w", encoding="utf-8", newline="").write(u)
            n += 1
print("RENAMED", n)""")
