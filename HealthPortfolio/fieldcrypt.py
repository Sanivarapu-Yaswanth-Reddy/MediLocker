"""Encryption of sensitive text in the database ("encryption at rest"), version 4.1.

Health text (conditions, allergies, medicines, notes, hospital records...) is stored
encrypted with AES-256-GCM. A copy of the database or a backup is unreadable without
the data key, which lives in config.py (or the DATA_KEYS environment variable on a host),
never in the database.

Stored form:   enc1:<key id>:<base64 of nonce + ciphertext + tag>
Text without that prefix is plain text from before version 4.1 and is returned unchanged,
so old rows keep working until encrypt_data.py has encrypted them.

GCM also detects changes: a ciphertext altered in the database fails to decrypt and is
shown as UNREADABLE instead of wrong data.

No Flask and no database here (like logic.py), so it is easy to test.
"""
import base64
import hashlib
import hmac
import os
import re

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PREFIX = "enc1"
AAD = b"health-portfolio/v1"            # bound into every ciphertext
UNREADABLE = "[unreadable: changed in the database, or the wrong data key]"
TOKEN_RE = re.compile(r"enc1:([a-z0-9]{1,8}):([A-Za-z0-9_\-]{38,}={0,2})\Z")
KEY_ID_RE = re.compile(r"[a-z0-9]{1,8}\Z")

# Which columns are encrypted, table by table (encrypt_data.py and the tests use this list).
ENCRYPTED = {
    "users": ("abha_number", "abha_address", "totp_secret", "totp_pending"),
    "staff": ("totp_secret", "totp_pending"),
    "health_records": ("remarks",),
    "conditions": ("name", "notes"),
    "allergies": ("substance", "reaction"),
    "medications": ("name", "dose", "how_often", "reason"),
    "checkups_done": ("notes",),
    "access_requests": ("purpose_note", "reason"),
    "visit_records": ("diagnosis", "treatment", "notes"),
    "reported_history": ("reporter_name", "text"),
    "grievances": ("text", "reply"),
    "share_links": ("label",),
    "documents": ("title",),
}
PRIMARY_KEYS = {"users": "user_id", "staff": "staff_id", "health_records": "record_id",
                "conditions": "condition_id", "allergies": "allergy_id", "medications": "medication_id",
                "checkups_done": "checkup_id", "access_requests": "request_id", "visit_records": "visit_id",
                "reported_history": "entry_id", "grievances": "grievance_id",
                "share_links": "link_id", "documents": "document_id"}


class DataKeyError(RuntimeError):
    """The data keys are missing or malformed."""


def new_key():
    """A fresh random 256-bit key, as text to paste into config.py."""
    return base64.urlsafe_b64encode(os.urandom(32)).decode()


def _decode_key(text):
    try:
        raw = base64.urlsafe_b64decode((text or "").strip().encode())
    except (ValueError, TypeError):
        raw = b""
    if len(raw) != 32:
        raise DataKeyError("A data key must be 32 random bytes in base64. Make one with: python encrypt_data.py --new-key")
    return raw


class Keyring:
    def __init__(self, keys, current, index_secret=""):
        if not keys or not isinstance(keys, dict):
            raise DataKeyError("No DATA_KEYS set. Make a key with: python encrypt_data.py --new-key "
                            "and put it in config.py (see the guide, section 'Encryption at rest').")
        self.keys = {}
        for kid, text in keys.items():
            if not KEY_ID_RE.match(kid or ""):
                raise DataKeyError(f"Key id {kid!r}: use 1-8 lowercase letters or digits, like k1.")
            self.keys[kid] = AESGCM(_decode_key(text))
        if current not in self.keys:
            raise DataKeyError(f"DATA_KEY_ID {current!r} is not one of the DATA_KEYS.")
        self.current = current
        # blind index key: lets the database spot duplicates without being able to read them.
        # It comes from SECRET_KEY, so rotating the data key leaves the fingerprints valid
        # (encrypt_data.py recomputes them anyway).
        self.index_key = hmac.new((index_secret or "no-secret").encode(), b"blind-index", hashlib.sha256).digest()

    def enc(self, text, key_id=None):
        if text is None:
            return None
        kid = key_id or self.current
        nonce = os.urandom(12)
        blob = nonce + self.keys[kid].encrypt(nonce, str(text).encode("utf-8"), AAD)
        return f"{PREFIX}:{kid}:{base64.urlsafe_b64encode(blob).decode()}"

    def dec(self, value):
        """Plain text for an encrypted value; anything else comes back unchanged."""
        if not isinstance(value, str) or not value.startswith(PREFIX + ":"):
            return value
        m = TOKEN_RE.match(value)
        if not m or m.group(1) not in self.keys:
            return UNREADABLE
        try:
            blob = base64.urlsafe_b64decode(m.group(2).encode())
            return self.keys[m.group(1)].decrypt(blob[:12], blob[12:], AAD).decode("utf-8")
        except (InvalidTag, ValueError):
            return UNREADABLE

    def key_id_of(self, value):
        m = TOKEN_RE.match(value) if isinstance(value, str) else None
        return m.group(1) if m else None

    def needs_work(self, value, target=None):
        """True when a stored value is plain text, or encrypted with another key than target."""
        if value is None or value == "":
            return False
        return self.key_id_of(value) != (target or self.current)

    def rotate(self, value, target=None):
        """Re-encrypt one stored value under the target key (plain text gets encrypted)."""
        plain = self.dec(value)
        if plain == UNREADABLE:
            raise ValueError("Can not re-encrypt a value that does not decrypt.")
        return self.enc(plain, target or self.current)

    def blind(self, text):
        """A keyed fingerprint of normalised text (case and spaces ignored) for duplicate checks."""
        norm = " ".join(str(text or "").split()).casefold()
        return hmac.new(self.index_key, norm.encode("utf-8"), hashlib.sha256).hexdigest()


_ring = None


def configure(keys, current, index_secret=""):
    global _ring
    _ring = Keyring(keys, current, index_secret)
    return _ring


def configure_from(config):
    """Read DATA_KEYS / DATA_KEY_ID (and SECRET_KEY for the blind index) from a config module."""
    return configure(getattr(config, "DATA_KEYS", None), getattr(config, "DATA_KEY_ID", "k1"),
                     getattr(config, "SECRET_KEY", ""))


def ring():
    if _ring is None:
        raise DataKeyError("fieldcrypt is not configured (no DATA_KEYS).")
    return _ring


def enc(text):
    return ring().enc(text)


def dec(value):
    return ring().dec(value) if _ring is not None else value


def blind(text):
    return ring().blind(text)


BYTES_MAGIC = b"HPENC1"


def enc_bytes(data):
    """Encrypt a file's bytes (the document vault). Same key and cipher as the text fields."""
    r = ring()
    nonce = os.urandom(12)
    kid = r.current.encode()
    return BYTES_MAGIC + bytes([len(kid)]) + kid + nonce + r.keys[r.current].encrypt(nonce, bytes(data), AAD + b"/file")


def dec_bytes(blob):
    """The original bytes, or None when the blob was changed or the key is wrong."""
    blob = bytes(blob or b"")
    if not blob.startswith(BYTES_MAGIC):
        return None
    r = ring()
    n = blob[len(BYTES_MAGIC)]
    pos = len(BYTES_MAGIC) + 1
    kid = blob[pos:pos + n].decode(errors="replace")
    nonce, body = blob[pos + n:pos + n + 12], blob[pos + n + 12:]
    if kid not in r.keys:
        return None
    try:
        return r.keys[kid].decrypt(nonce, body, AAD + b"/file")
    except (InvalidTag, ValueError):
        return None


def is_encrypted(value):
    return isinstance(value, str) and bool(TOKEN_RE.match(value))


def decrypt_row(row):
    """Decrypt every encrypted value in a result row (a dict) in place."""
    if _ring is None:
        return row
    for k, v in row.items():
        if isinstance(v, str) and v.startswith(PREFIX + ":"):
            row[k] = _ring.dec(v)
    return row


def parse_env_keys(text):
    """'k1:BASE64,k2:BASE64' (the DATA_KEYS environment variable) -> {'k1': 'BASE64', ...}"""
    keys = {}
    for part in (text or "").split(","):
        if part.strip():
            kid, _, key = part.strip().partition(":")
            keys[kid.strip()] = key.strip()
    return keys
