"""Phone health apps (version 5.0).

- /lifestyle/import: an Apple Health export (zip or xml) becomes a preview; after the
  person confirms, steps, weight and sleep fill EMPTY boxes of the lifestyle log, and blood pressure
  and resting heart rate are saved as results on days that have none. Nothing typed by the person is
  overwritten. The file is read in memory and never stored.
"""
import json
from datetime import date, timedelta
from decimal import Decimal

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

import health_import as H
from app import PHONE_IMPORT_MAX_BYTES, login_required, save_result, tests_by_id
from db import commit, execute, insert, query_one

bp = Blueprint("phone", __name__)
RESULT_FIELDS = {"systolic": 3, "diastolic": 4, "resting_heart_rate": 2}
LIFESTYLE_FIELDS = ("steps", "weight_kg", "sleep_hours")


def _to_json(days):
    return json.dumps({d.isoformat(): {k: str(v) for k, v in vals.items()} for d, vals in sorted(days.items())})


def _from_json(text):
    """The confirmed preview, checked again (the browser could have changed it)."""
    try:
        raw = json.loads(text or "{}")
    except ValueError:
        return {}
    out = {}
    for day, vals in raw.items() if isinstance(raw, dict) else []:
        try:
            d = date.fromisoformat(day)
        except (TypeError, ValueError):
            continue
        clean = {}
        for k, v in (vals or {}).items():
            if k in H.FIELDS:
                n = H._dec(v)
                if n is not None and H._ok(k, n):
                    clean[k] = int(n) if k in ("steps", "systolic", "diastolic", "resting_heart_rate") else n
        if clean and date.today() - timedelta(days=H.DAYS) <= d <= date.today():
            out[d] = clean
    return out


@bp.route("/lifestyle/import", methods=["GET", "POST"])
@login_required
def phone_import():
    user = g.user
    uid = user["user_id"]
    error, preview = None, None
    if request.method == "POST" and request.form.get("action") == "confirm":
        days = _from_json(request.form.get("payload"))
        tests = tests_by_id()
        filled = saved = 0
        for d, vals in sorted(days.items()):
            if d < user["date_of_birth"]:
                continue
            row = query_one("SELECT * FROM lifestyle_records WHERE user_id = %s AND record_date = %s", (uid, d))
            new = {k: vals[k] for k in LIFESTYLE_FIELDS if k in vals and (row is None or row[k] is None)}
            if new and row is None:
                cols = ", ".join(new)
                insert(f"INSERT INTO lifestyle_records (user_id, record_date, {cols}) VALUES (%s, %s, {', '.join(['%s'] * len(new))})",
                       (uid, d, *new.values()))          # column names come from LIFESTYLE_FIELDS, never from the file
                filled += len(new)
            elif new:
                sets = ", ".join(f"{k} = %s" for k in new)
                execute(f"UPDATE lifestyle_records SET {sets} WHERE lifestyle_id = %s", (*new.values(), row["lifestyle_id"]))
                filled += len(new)
            for field, tid in RESULT_FIELDS.items():
                if field in vals and not query_one("SELECT 1 AS x FROM health_records WHERE user_id = %s AND test_id = %s AND test_date = %s",
                                                   (uid, tid, d)):
                    save_result(user, {"test": tests[tid], "value": Decimal(vals[field]), "test_date": d,
                                       "remarks": "Imported from a phone health app"})
                    saved += 1
        commit()
        flash(f"Imported: {filled} lifestyle value{'s' if filled != 1 else ''} and {saved} result{'s' if saved != 1 else ''}. "
              "Days you had already filled in were left as they were.", "success")
        return redirect(url_for("lifestyle_page"))
    if request.method == "POST":
        upload = request.files.get("file")
        data = upload.read(PHONE_IMPORT_MAX_BYTES + 1) if upload and upload.filename else b""
        try:
            if not data:
                raise H.ImportError_("Choose the export file from your phone.")
            if len(data) > PHONE_IMPORT_MAX_BYTES:
                raise H.ImportError_("That file is too big for this page.")
            days = H.parse_apple(H.open_apple_export(data))
            if not days:
                raise H.ImportError_(f"Nothing from the last {H.DAYS} days was found in that file.")
            preview = {"summary": H.summary(days), "payload": _to_json(days), "source": upload.filename[:80],
                       "sample": [(d, days[d]) for d in sorted(days)[-7:]]}
        except H.ImportError_ as e:
            error = str(e)
    return render_template("phone_import.html", error=error, preview=preview, days=H.DAYS,
                           max_mb=PHONE_IMPORT_MAX_BYTES // (1024 * 1024))
