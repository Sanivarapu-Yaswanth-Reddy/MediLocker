"""Encrypted backups of the MySQL database (version 4.1). A developer/operator tool (not in the zip).

    python dev/backup_db.py                       back up `healthcare` to dev/backups/healthcare_<date-time>.sql.enc
    python dev/backup_db.py --name before_x       ...as healthcare_before_x_<date>.sql.enc
    python dev/backup_db.py --passphrase          encrypt with a passphrase you type instead of the data key
    python dev/backup_db.py --encrypt-file F.sql  encrypt an existing plain backup into F.sql.enc (F.sql is kept:
                                                  delete it yourself once the .enc file restores correctly)

The dump never touches the disk unencrypted: mysqldump's output is compressed and encrypted
(AES-256-GCM) in memory. By default it uses the app's current data key (DATA_KEYS in config.py), so
restoring needs config.py, which you must keep a copy of anyway. With --passphrase the key comes from
the passphrase (scrypt), so the backup can be restored even without config.py.
Restore with dev/restore_db.py.
"""
import base64
import getpass
import gzip
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(os.path.dirname(HERE), "HealthPortfolio")
BACKUPS = os.path.join(HERE, "backups")
MAGIC = b"HPBACKUP1\n"
AAD = b"health-portfolio-backup/v1"
WIN_BIN = r"C:\Program Files\MySQL\MySQL Server 8.0\bin"


def tool(name):
    """mysqldump / mysql: from the environment (MYSQLDUMP, MYSQL), the PATH, or the usual Windows folder."""
    found = os.environ.get(name.upper()) or shutil.which(name) or os.path.join(WIN_BIN, name + ".exe")
    if not os.path.exists(found) and not shutil.which(found):
        sys.exit(f"Can't find {name}. Put MySQL's bin folder on the PATH or set {name.upper()}.")
    return found


def load_config():
    sys.path.insert(0, PROJECT)
    import config
    return config


def passphrase_key(passphrase, salt):
    return Scrypt(salt=salt, length=32, n=2 ** 15, r=8, p=1).derive(passphrase.encode("utf-8"))


def data_key(config, key_id=None):
    import fieldcrypt
    keys = getattr(config, "DATA_KEYS", None) or {}
    kid = key_id or getattr(config, "DATA_KEY_ID", "k1")
    if kid not in keys:
        sys.exit(f"Data key {kid!r} is not in DATA_KEYS (config.py).")
    return kid, fieldcrypt._decode_key(keys[kid])


def ask_passphrase(twice=True):
    p = os.environ.get("BACKUP_PASSPHRASE") or getpass.getpass("Backup passphrase (12+ characters): ")
    if len(p) < 12:
        sys.exit("Use a passphrase of at least 12 characters.")
    if twice and not os.environ.get("BACKUP_PASSPHRASE") and getpass.getpass("Repeat it: ") != p:
        sys.exit("The two passphrases do not match.")
    return p


def seal(plain, config, use_passphrase):
    """Compress + encrypt. Returns the bytes of a .sql.enc file."""
    if use_passphrase:
        salt = os.urandom(16)
        key = passphrase_key(ask_passphrase(), salt)
        header = {"method": "passphrase", "kdf": "scrypt", "n": 2 ** 15, "r": 8, "p": 1,
                  "salt": base64.b64encode(salt).decode()}
    else:
        kid, key = data_key(config)
        header = {"method": "data_key", "key_id": kid}
    header["created"] = datetime.now().isoformat(timespec="seconds")
    nonce = os.urandom(12)
    body = AESGCM(key).encrypt(nonce, gzip.compress(plain, 9), AAD)
    return MAGIC + json.dumps(header).encode() + b"\n" + nonce + body


def open_sealed(blob, config=None):
    """Decrypt a .sql.enc file's bytes back into the SQL text (bytes)."""
    if not blob.startswith(MAGIC):
        raise ValueError("Not a Health Portfolio encrypted backup.")
    rest = blob[len(MAGIC):]
    line, rest = rest.split(b"\n", 1)
    header = json.loads(line)
    if header["method"] == "passphrase":
        key = passphrase_key(ask_passphrase(twice=False), base64.b64decode(header["salt"]))
    else:
        _, key = data_key(config or load_config(), header["key_id"])
    return gzip.decompress(AESGCM(key).decrypt(rest[:12], rest[12:], AAD)), header


def dump(config, database):
    env = dict(os.environ, MYSQL_PWD=config.DB_PASSWORD)
    r = subprocess.run([tool("mysqldump"), "-u", config.DB_USER, "-h", "127.0.0.1", "-P", str(config.DB_PORT),
                        "--default-character-set=utf8mb4", "--single-transaction", "--routines", "--databases", database],
                       env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit("mysqldump failed: " + r.stderr.decode(errors="replace").strip())
    return r.stdout


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print(f"Saved {path} ({len(data) // 1024} KB, encrypted).")


def main(argv):
    config = load_config()
    use_pass = "--passphrase" in argv
    if "--encrypt-file" in argv:
        src = argv[argv.index("--encrypt-file") + 1]
        write(src + ".enc", seal(open(src, "rb").read(), config, use_pass))
        print(f"Check it with:  python dev/restore_db.py {src}.enc --check   then delete the plain {os.path.basename(src)} yourself.")
        return 0
    database = os.environ.get("DB_NAME", config.DB_NAME)
    name = argv[argv.index("--name") + 1] if "--name" in argv else None
    stamp = datetime.now().strftime("%Y-%m-%d" if name else "%Y-%m-%d_%H%M")
    path = os.path.join(BACKUPS, f"{database}_{name + '_' if name else ''}{stamp}.sql.enc")
    write(path, seal(dump(config, database), config, use_pass))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
