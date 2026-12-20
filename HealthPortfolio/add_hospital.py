"""For the person who runs MediLocker: add a hospital and its first admin account.

    python add_hospital.py "City Care Hospital" Bengaluru admin_username "Admin Full Name"
    python add_hospital.py "City Care Hospital" Bengaluru admin_username "Admin Full Name" --hfr IN2910000123

It prints the new Hospital Code and a temporary password for the admin, who must choose their
own password at the first login and then adds doctors, nurses and desk staff in the portal
(/hospital/staff). Only add hospitals you have checked are real (later: the national facility
registry, HFR, does this check).
"""
import sys

try:
    import config  # noqa: F401  your own settings, on your computer
except ImportError:  # on a host there is no config.py: settings come from environment variables
    import config_env
    sys.modules["config"] = config_env

from app import app  # noqa: E402
from db import commit  # noqa: E402
from logic import check_username  # noqa: E402
from medilocker import create_hospital  # noqa: E402


def main(argv):
    hfr = None
    if "--hfr" in argv:
        i = argv.index("--hfr")
        from standards import clean_hfr
        hfr, err = clean_hfr(argv[i + 1] if i + 1 < len(argv) else "")
        if err or not hfr:
            print("Not added:", err or "give the HFR ID after --hfr")
            return 1
        argv = argv[:i] + argv[i + 2:]
    if len(argv) != 4:
        print(__doc__)
        return 2
    name, city, username, admin_name = (a.strip() for a in argv)
    err = check_username(username) or (None if name and admin_name else "Hospital name and admin name are needed.")
    if err:
        print("Not added:", err)
        return 1
    with app.app_context():
        hid, code, password = create_hospital(name[:120], city[:80] or None, username, admin_name[:100], hfr_id=hfr)
        commit()
    print(f"Added {name} ({city}).")
    print(f"  Hospital Code:      {code}")
    print(f"  Admin username:     {username}")
    print(f"  Temporary password: {password}   (shown only now; they choose their own at the first login)")
    print("  Staff log in at /hospital/login")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
