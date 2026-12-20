"""Reset a user's password from the server, for someone who lost their recovery code.

Run it on the computer where the app and MySQL run (only the person who runs the
app can do this, which is what keeps it safe):

    python reset_password.py USERNAME

It asks for a new password (or makes a temporary one), unlocks the account,
logs the user out everywhere, and prints a NEW recovery code to give to them.

Version 4.1, for someone who lost the phone with their authenticator app AND their backup codes:

    python reset_password.py USERNAME --reset-2fa              turn off a patient's two-step sign-in
    python reset_password.py --staff HOSPITALCODE USERNAME     hospital staff: temporary password, and
                                                               two-step sign-in is set up again at login

Check that it is really them first (in person, with an ID), because this removes a protection.
"""
import getpass
import secrets
import sys

from werkzeug.security import generate_password_hash

from app import app, new_recovery_code, normalise_code
from db import commit, execute, query_one
from logic import check_password


def temporary_password():
    # letters and digits, so it always passes check_password
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(12))
        if any(c.isdigit() for c in pw) and any(c.isalpha() for c in pw):
            return pw


def reset_two_step(username):
    with app.app_context():
        n = execute("""UPDATE users SET totp_secret = NULL, totp_pending = NULL, totp_last_step = NULL, backup_hashes = NULL,
                              failed_logins = 0, locked_until = NULL WHERE username = %s""", (username,))
        commit()
    print(f"Two-step sign-in turned off for {username}; they can turn it on again in Profile." if n else f"No user called {username!r}.")
    return 0 if n else 1


def reset_staff(code, username):
    from locker_logic import clean_code, new_temp_password
    pw = new_temp_password()
    with app.app_context():
        n = execute("""UPDATE staff SET password_hash = %s, must_change_password = TRUE, failed_logins = 0, locked_until = NULL,
                              totp_secret = NULL, totp_pending = NULL, totp_last_step = NULL, backup_hashes = NULL
                       WHERE username = %s AND hospital_id = (SELECT hospital_id FROM hospitals WHERE hospital_code = %s)""",
                    (generate_password_hash(pw), username, clean_code(code)))
        commit()
    if not n:
        print(f"No staff member {username!r} at hospital {code!r}.")
        return 1
    print(f"Done. Temporary password for {username}: {pw}   (they choose their own and set up two-step sign-in at login)")
    return 0


def main(argv):
    if len(argv) == 3 and argv[2] == "--reset-2fa":
        return reset_two_step(argv[1].strip())
    if len(argv) == 4 and argv[1] == "--staff":
        return reset_staff(argv[2], argv[3].strip())
    if len(argv) != 2:
        print(__doc__)
        return 2
    username = argv[1].strip()
    with app.app_context():
        user = query_one("SELECT user_id, username, name FROM users WHERE username = %s", (username,))
        if not user:
            print(f"No user called {username!r}.")
            return 1
        print(f"Resetting the password of {user['username']} ({user['name']}).")
        typed = getpass.getpass("New password (press Enter to make a temporary one): ")
        if typed:
            err = check_password(typed, user["username"])
            if err:
                print(err)
                return 1
            if getpass.getpass("Repeat it: ") != typed:
                print("The two passwords do not match. Nothing was changed.")
                return 1
            password = typed
        else:
            password = temporary_password()

        code = new_recovery_code()
        execute("""UPDATE users SET password_hash = %s, recovery_hash = %s,
                          failed_logins = 0, locked_until = NULL
                   WHERE user_id = %s""",
                (generate_password_hash(password), generate_password_hash(normalise_code(code)),
                 user["user_id"]))
        commit()

    print("\nDone. The account is unlocked and logged out everywhere.")
    if not typed:
        print(f"  Temporary password: {password}   (ask them to change it in Profile)")
    print(f"  New recovery code:  {code}")
    print("Give these to the user privately. They are not shown again.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
