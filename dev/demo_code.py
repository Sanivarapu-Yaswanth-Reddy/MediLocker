"""Print the current sign-in code for the DEMO hospital staff (City Care Hospital (demo)).

    python dev/demo_code.py

The demo staff accounts share a public, demo-only authenticator secret (see seed_demo.py), so this
works without a phone. It is a developer tool: it is not in the shared zip, and real accounts each
have their own secret that never leaves the server.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "HealthPortfolio"))
import twofactor  # noqa: E402

SECRET = "DEMOCITYDEMOCITYDEMOCITYDEMOCITY"   # = seed_demo.DEMO_TOTP_SECRET

if __name__ == "__main__":
    left = twofactor.STEP - int(time.time()) % twofactor.STEP
    print(f"{twofactor.totp(SECRET)}   (changes in {left} s)")
