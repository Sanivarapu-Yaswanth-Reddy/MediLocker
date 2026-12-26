"""Settings for a hosted server, read ONLY from environment variables.

Your own config.py (with your MySQL password) is never uploaded: it is in .gitignore.
On a host there is no config.py, so wsgi.py and send_reminders.py use this file instead.
Set the variables in the host's control panel (see section 4.7 of the guide).
"""
import os

import fieldcrypt


def _required(name):
    value = os.environ.get(name, "")
    if not value:
        raise RuntimeError(f"Set the {name} environment variable on the host.")
    return value


DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", "3306"))
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
DB_NAME = os.environ.get("DB_NAME", "healthcare")

SECRET_KEY = _required("SECRET_KEY")
if len(SECRET_KEY) < 32 or SECRET_KEY.lower().startswith(("replace", "set-", "change", "your")):
    raise RuntimeError("SECRET_KEY looks like a placeholder. Make one with: "
                       "python -c \"import secrets; print(secrets.token_hex(32))\"")

# safe defaults for a real server: debugging off, https on
DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"
SECURE_COOKIES = os.environ.get("SECURE_COOKIES", "1") == "1"
BEHIND_PROXY = os.environ.get("BEHIND_PROXY", "1") == "1"

APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:5000").rstrip("/")
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
MAIL_FROM = os.environ.get("MAIL_FROM", "Health Portfolio <no-reply@example.org>")

# version 4.1: the data key(s) for encryption at rest, as  k1:BASE64  (or  k1:BASE64,k2:BASE64  while rotating)
DATA_KEYS = fieldcrypt.parse_env_keys(_required("DATA_KEYS"))
DATA_KEY_ID = os.environ.get("DATA_KEY_ID", "k1")
GRIEVANCE_NAME = os.environ.get("GRIEVANCE_NAME", "Health Portfolio grievance officer")
GRIEVANCE_EMAIL = _required("GRIEVANCE_EMAIL")
