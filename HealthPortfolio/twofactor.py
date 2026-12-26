"""Two-step sign-in with an authenticator app (version 4.1).

The standard every free authenticator app uses (Google Authenticator, Microsoft
Authenticator, Aegis, FreeOTP...): TOTP, RFC 6238. The app and the server share a
secret; every 30 seconds both work out the same 6-digit code from the secret and the
clock. Nothing is sent by SMS, so it costs nothing and works without a phone signal.

Backup codes are for a lost phone: each works once and only a keyed hash is stored.

No Flask and no database here (like logic.py), so it is easy to test.
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote, urlencode

STEP = 30            # seconds per code
DIGITS = 6
WINDOW = 1           # also accept the code just before and just after (clocks drift a little)
BACKUP_COUNT = 10
BACKUP_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no 0/O or 1/I/L to mix up
ISSUER = "Health Portfolio"


def new_secret():
    """160 random bits in base32 (32 letters and digits), the form authenticator apps expect."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _key(secret_b32):
    s = "".join((secret_b32 or "").split()).upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def hotp(key_bytes, counter, digits=DIGITS, digest=hashlib.sha1):
    """RFC 4226: the code for one counter value."""
    mac = hmac.new(key_bytes, struct.pack(">Q", counter), digest).digest()
    offset = mac[-1] & 0x0F
    number = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10 ** digits).zfill(digits)


def step_at(t=None):
    return int((time.time() if t is None else t) // STEP)


def totp(secret_b32, t=None, digits=DIGITS):
    return hotp(_key(secret_b32), step_at(t), digits)


def clean_code(text):
    return "".join(ch for ch in (text or "") if ch.isdigit())


def verify(secret_b32, code, last_step=None, t=None):
    """The time step the code belongs to, or None. A step at or before last_step is refused,
    so a code that was seen (over a shoulder, or in a phishing page) can't be used again."""
    code = clean_code(code)
    if not secret_b32 or len(code) != DIGITS:
        return None
    try:
        key = _key(secret_b32)
    except (ValueError, TypeError):
        return None
    now = step_at(t)
    for step in range(now - WINDOW, now + WINDOW + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(hotp(key, step), code):
            return step
    return None


def otpauth_uri(secret_b32, account, issuer=ISSUER):
    """The link inside the QR code an authenticator app scans."""
    label = quote(f"{issuer}:{account}")
    return f"otpauth://totp/{label}?" + urlencode({"secret": secret_b32, "issuer": issuer,
                                                    "digits": DIGITS, "period": STEP})


def format_secret(secret_b32):
    """Groups of 4, for typing the secret into an app by hand."""
    return " ".join(secret_b32[i:i + 4] for i in range(0, len(secret_b32), 4))

# ---------------------------------------------------------------- backup codes


def new_backup_codes(n=BACKUP_COUNT):
    out = []
    for _ in range(n):
        raw = "".join(secrets.choice(BACKUP_ALPHABET) for _ in range(10))
        out.append(raw[:5] + "-" + raw[5:])
    return out


def _norm_backup(text):
    return "".join(ch for ch in (text or "").upper() if ch.isalnum())


def backup_hash(code, key):
    return hmac.new(key.encode(), b"backup:" + _norm_backup(code).encode(), hashlib.sha256).hexdigest()


def hash_backup_codes(codes, key):
    return ",".join(backup_hash(c, key) for c in codes)


def use_backup(code, stored, key):
    """(True, the stored list without that code) when code is one of the unused codes."""
    norm = _norm_backup(code)
    hashes = [h for h in (stored or "").split(",") if h]
    if len(norm) != 10:
        return False, stored
    mine = backup_hash(norm, key)
    for h in hashes:
        if hmac.compare_digest(h, mine):
            return True, ",".join(x for x in hashes if x != h)
    return False, stored


def backup_left(stored):
    return len([h for h in (stored or "").split(",") if h])
