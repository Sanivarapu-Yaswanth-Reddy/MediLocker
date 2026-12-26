"""Sending email (confirmation links and reminders).

With SMTP_HOST set in config.py (or the environment) the message is sent through that mail
server. Without it, nothing leaves the computer: the message is written as a .eml file into
the "outbox" folder, which is how the app is developed and tested.
"""
import os
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import config

OUTBOX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outbox")
EMAIL_RE = re.compile(r"[^@\s<>\"',;]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?)+")


def setting(name, default=""):
    """A setting from config.py, with a default for config files from before version 3.2."""
    return getattr(config, name, default)


def is_configured():
    return bool(setting("SMTP_HOST"))


def valid_email(text):
    text = (text or "").strip()
    return text if len(text) <= 254 and EMAIL_RE.fullmatch(text) else None


def send(to, subject, body, outbox=False):
    """Send a plain-text email. Returns ("sent", None) or ("saved", path of the .eml file).
    outbox=True writes the file even when a mail server is set up (a dry run).
    Raises OSError / smtplib.SMTPException when a configured mail server refuses it."""
    msg = EmailMessage()
    msg["From"] = setting("MAIL_FROM", "Health Portfolio <no-reply@example.org>")
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="health-portfolio")
    msg.set_content(body)

    if outbox or not is_configured():
        os.makedirs(OUTBOX, exist_ok=True)
        safe_to = re.sub(r"[^A-Za-z0-9]+", "_", to)[:40]
        path = os.path.join(OUTBOX, f"{datetime.now():%Y%m%d-%H%M%S-%f}-{safe_to}.eml")
        with open(path, "wb") as f:
            f.write(bytes(msg))
        return "saved", path

    port = int(setting("SMTP_PORT", 587))
    context = ssl.create_default_context()
    if port == 465:
        server = smtplib.SMTP_SSL(setting("SMTP_HOST"), port, timeout=20, context=context)
    else:
        server = smtplib.SMTP(setting("SMTP_HOST"), port, timeout=20)
    with server:
        if port != 465:
            server.starttls(context=context)
        if setting("SMTP_USER"):
            server.login(setting("SMTP_USER"), setting("SMTP_PASSWORD"))
        server.send_message(msg)
    return "sent", None
