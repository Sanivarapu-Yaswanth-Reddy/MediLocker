"""Renames the app from "Health Portfolio" to "MediLocker" everywhere people see the name.

    python dev/rename_medilocker.py

The project folder names stay (HealthPortfolio/, Health_Portfolio_App.zip) so paths and the
PythonAnywhere setup keep working. config.py (real secrets) is never touched.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = os.path.join(ROOT, "HealthPortfolio")
SKIP = {os.path.join(APP, "config.py")}
EXT = {".py", ".html", ".css", ".js", ".svg", ".md", ".yaml", ".txt", ".json"}

# special cases first, where a plain swap would read badly
SPECIAL = [
    ("Security of Health Portfolio and MediLocker", "Security of MediLocker"),
    ("<p>Health Portfolio keeps your personal health record, and MediLocker lets hospitals you approve open it.",
     "<p>MediLocker keeps your personal health record and lets hospitals you approve open it."),
    ('"short_name": "Health"', '"short_name": "MediLocker"'),
    ("हेल्थ पोर्टफोलियो", "मेडीलॉकर"),
]


def files():
    for folder, dirs, names in os.walk(APP):
        dirs[:] = [d for d in dirs if d not in {"__pycache__", ".pytest_cache", "outbox"}]
        for n in names:
            p = os.path.join(folder, n)
            if p not in SKIP and os.path.splitext(n)[1] in EXT:
                yield p
    yield os.path.join(HERE, "config_template.py")


def main():
    changed = 0
    for p in files():
        text = open(p, encoding="utf-8").read()
        new = text
        for a, b in SPECIAL:
            new = new.replace(a, b)
        new = new.replace("Health Portfolio", "MediLocker")
        if new != text:
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(new)
            changed += 1
            print("renamed in", os.path.relpath(p, ROOT))
    print(changed, "files changed")
    left = [p for p in files() if "Health Portfolio" in open(p, encoding="utf-8").read()]
    if left:
        sys.exit(f"still says Health Portfolio: {left}")


if __name__ == "__main__":
    main()
