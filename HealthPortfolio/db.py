"""Database helpers.

One connection is opened per request (the first time a page needs it), kept in
Flask's `g`, and closed automatically when the request ends. If the page
crashed half-way, the unfinished changes are rolled back, so the database is
never left half-updated.

Version 4.1: health text is stored encrypted (see fieldcrypt.py). Every value read
with query() / query_one() is decrypted here, in one place, so pages get plain text;
the code that saves health text calls fieldcrypt.enc() itself.
"""
import mysql.connector
from flask import g
import config
import fieldcrypt

fieldcrypt.configure_from(config)   # stops with a clear message if config.py has no DATA_KEYS


def connect():
    return mysql.connector.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        connection_timeout=5,  # fail in 5 seconds instead of loading forever
    )


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def query(sql, args=()):
    """Run a SELECT and return a list of dictionaries."""
    cur = get_db().cursor(dictionary=True)
    try:
        cur.execute(sql, args)
        return [fieldcrypt.decrypt_row(row) for row in cur.fetchall()]
    finally:
        cur.close()


def query_one(sql, args=()):
    """Run a SELECT and return the first row as a dictionary, or None."""
    rows = query(sql, args)
    return rows[0] if rows else None


def execute(sql, args=()):
    """Run INSERT / UPDATE / DELETE. Returns the number of rows changed."""
    cur = get_db().cursor()
    try:
        cur.execute(sql, args)
        return cur.rowcount
    finally:
        cur.close()


def insert(sql, args=()):
    """Run an INSERT. Returns the new row's id."""
    cur = get_db().cursor()
    try:
        cur.execute(sql, args)
        return cur.lastrowid
    finally:
        cur.close()


def commit():
    get_db().commit()


def close_db(error=None):
    conn = g.pop("db", None)
    if conn is None:
        return
    try:
        conn.rollback()  # throws away anything not committed; harmless after a commit
    except Exception:
        pass
    try:
        conn.close()
    except Exception:
        pass


def init_app(app):
    app.teardown_appcontext(close_db)
