"""Builds Health_Portfolio_App.zip: the app, the guide and a README, safe to send to someone else.

    python dev/make_share_zip.py              writes Health_Portfolio_App.zip in the project root
    python dev/make_share_zip.py OUT.zip      writes somewhere else

config.py inside the zip is dev/config_template.py (empty MySQL password, placeholder secret key);
README.md is dev/share_README.md. The build stops if your real password or SECRET_KEY is in any file.
"""
import os, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_guide as bg  # noqa: E402

SKIP_DIRS = {"__pycache__", ".pytest_cache", "outbox"}
SKIP_EXT = {".pyc", ".db", ".log"}
TOP = "Health_Portfolio_App"


def files():
    """(name inside the zip, bytes) for every file to ship."""
    for folder, dirs, names in os.walk(bg.PROJECT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            if os.path.splitext(name)[1] in SKIP_EXT:
                continue
            full = os.path.join(folder, name)
            rel = os.path.relpath(full, bg.PROJECT).replace(os.sep, "/")
            src = bg.CLEAN_CONFIG if rel == "config.py" else full
            yield f"{TOP}/HealthPortfolio/{rel}", open(src, "rb").read()
    yield f"{TOP}/Health_Portfolio_Project.md", bg.build().encode("utf-8")
    yield f"{TOP}/README.md", open(os.path.join(bg.HERE, "share_README.md"), "rb").read()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(bg.ROOT, "Health_Portfolio_App.zip")
    items = list(files())
    for name, data in items:
        bg.assert_clean(data.decode("utf-8", "replace"), name)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in items:
            z.writestr(name, data)
    print("wrote", out, len(items), "files,", os.path.getsize(out) // 1024, "KB")
