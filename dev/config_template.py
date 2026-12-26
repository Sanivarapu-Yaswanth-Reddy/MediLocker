# Settings for the app. NEVER upload this file (it is listed in .gitignore).
#
# Each value can also come from an environment variable with the same name,
# which is how a hosting service passes secrets in. On your own computer you can
# simply type the values in the quotes below.
import os

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", "3306"))
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")          # <-- type YOUR MySQL password in the quotes
DB_NAME = os.environ.get("DB_NAME", "healthcare")

# Generate one with:  python -c "import secrets; print(secrets.token_hex(32))"
# and paste it in place of the placeholder below.
SECRET_KEY = os.environ.get("SECRET_KEY", "replace-with-a-long-random-string")

# True only while developing on your own computer. Must be False on a real server.
DEBUG = os.environ.get("FLASK_DEBUG", "1") == "1"

# Set to True when the site is served over https (any real deployment).
SECURE_COOKIES = os.environ.get("SECURE_COOKIES", "0") == "1"

# ---------------------------------------------------------------- version 3.2: online and reminders
# The address people use to open the app, e.g. https://health.example.org (used for links in emails).
APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:5000").rstrip("/")

# Set BEHIND_PROXY=1 on a host that puts HTTPS in front of the app (Render, Railway, nginx...),
# so the app knows the visitor used https.
BEHIND_PROXY = os.environ.get("BEHIND_PROXY", "0") == "1"

# Mail server for reminder and confirmation emails. Leave SMTP_HOST empty while developing:
# emails are then written as files into the "outbox" folder instead of being sent.
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
MAIL_FROM = os.environ.get("MAIL_FROM", "Health Portfolio <no-reply@example.org>")

# ---------------------------------------------------------------- version 4.1: encryption at rest
# The key that encrypts health text in the database. Make one with:
#     python encrypt_data.py --new-key
# and paste it in place of the empty quotes. KEEP A COPY somewhere safe and separate
# (a password manager or a USB stick): without it the encrypted data can never be read again.
DATA_KEYS = {"k1": os.environ.get("DATA_KEY", "")}
DATA_KEY_ID = "k1"

# Who answers privacy questions and grievances (shown on the privacy notice; grievances are emailed here).
GRIEVANCE_NAME = os.environ.get("GRIEVANCE_NAME", "Health Portfolio grievance officer")
GRIEVANCE_EMAIL = os.environ.get("GRIEVANCE_EMAIL", "grievance@example.org")
