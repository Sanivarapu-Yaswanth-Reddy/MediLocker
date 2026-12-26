"""Reading data from phone health apps (version 5.0). No Flask and no database here.

- Apple Health: the iPhone Health app's "Export All Health Data" gives export.zip with
  apple_health_export/export.xml inside. The file is read as a stream (it can be large), only the
  record types below are used, and it is parsed with defusedxml, so XML entity tricks ("billion
  laughs") and references to outside files are refused.
It gives {date: {field: value}} for the last DAYS days, one value per field per day:
steps are added up, sleep is added up per night (ending that morning), weight, blood pressure and
resting heart rate keep the day's last reading.
"""
import io
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from defusedxml.ElementTree import iterparse   # refuses entity tricks and outside files (XML attacks)
from defusedxml import DefusedXmlException

DAYS = 365
FIELDS = ("steps", "weight_kg", "sleep_hours", "systolic", "diastolic", "resting_heart_rate")
LIMITS = {"steps": (0, 150000), "weight_kg": (25, 350), "sleep_hours": (0, 24), "systolic": (60, 260), "diastolic": (30, 160),
          "resting_heart_rate": (25, 220)}
APPLE = {
    "HKQuantityTypeIdentifierStepCount": "steps",
    "HKQuantityTypeIdentifierBodyMass": "weight_kg",
    "HKQuantityTypeIdentifierBloodPressureSystolic": "systolic",
    "HKQuantityTypeIdentifierBloodPressureDiastolic": "diastolic",
    "HKQuantityTypeIdentifierRestingHeartRate": "resting_heart_rate",
    "HKCategoryTypeIdentifierSleepAnalysis": "sleep_hours",
}
ASLEEP = ("HKCategoryValueSleepAnalysisAsleep",)   # Asleep, AsleepCore, AsleepDeep, AsleepREM, AsleepUnspecified
MAX_XML_BYTES = 400 * 1024 * 1024


class ImportError_(ValueError):
    """The file can't be read; the message says why, in plain words."""


def _when(text):
    """'2026-11-30 07:12:00 +0530' -> datetime (local time as written)."""
    return datetime.strptime(text[:19], "%Y-%m-%d %H:%M:%S")


def _dec(text):
    try:
        d = Decimal(str(text).strip())
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def _ok(field, value):
    lo, hi = LIMITS[field]
    return value is not None and lo <= value <= hi


def _store(days, day, field, value, add=False):
    if not _ok(field, value) and not add:
        return
    slot = days.setdefault(day, {})
    if add:
        slot[field] = slot.get(field, 0) + value
    else:
        slot[field] = value


def _finish(days, today):
    """Round, drop impossible totals and anything older than DAYS days or in the future."""
    start = today - timedelta(days=DAYS)
    out = {}
    for day, vals in days.items():
        if not (start <= day <= today):
            continue
        clean = {}
        for k, v in vals.items():
            if k == "steps":
                v = int(v)
            elif k == "sleep_hours":
                v = Decimal(v).quantize(Decimal("0.1"))
            elif k == "weight_kg":
                v = Decimal(v).quantize(Decimal("0.1"))
            else:
                v = int(Decimal(v).quantize(Decimal("1")))
            if _ok(k, v):
                clean[k] = v
        if clean:
            out[day] = clean
    return out


def open_apple_export(data):
    """export.xml bytes from export.zip (or from an export.xml uploaded on its own)."""
    if data[:2] == b"PK":
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ImportError_("That zip file is damaged. Export it again from the Health app.")
        names = [n for n in z.namelist() if n.endswith("export.xml") and "cda" not in n.lower()]
        if not names:
            raise ImportError_("No export.xml was found in the zip. Use 'Export All Health Data' in the iPhone Health app.")
        info = z.getinfo(names[0])
        if info.file_size > MAX_XML_BYTES:
            raise ImportError_("That export is too large to read here. Export a shorter period.")
        return z.read(names[0])
    return data


def parse_apple(xml_bytes, today=None):
    today = today or date.today()
    head = xml_bytes[:200000]
    if b"<!ENTITY" in head:
        raise ImportError_("This file declares XML entities, which an Apple Health export never does. It was not read.")
    if b"<HealthData" not in head:
        raise ImportError_("This is not an Apple Health export (no HealthData).")
    days = {}
    try:
        for _, el in iterparse(io.BytesIO(xml_bytes), events=("end",)):
            if el.tag != "Record":
                if el.tag not in ("HealthData", "Me", "ExportDate"):
                    el.clear()
                continue
            field = APPLE.get(el.get("type"))
            if field:
                start, end = el.get("startDate"), el.get("endDate")
                try:
                    t_end = _when(end or start)
                    t_start = _when(start or end)
                except (TypeError, ValueError):
                    el.clear()
                    continue
                if field == "sleep_hours":
                    if (el.get("value") or "").startswith(ASLEEP):
                        hours = Decimal((t_end - t_start).total_seconds()) / 3600
                        if 0 < hours <= 24:
                            _store(days, t_end.date(), field, hours, add=True)
                else:
                    v = _dec(el.get("value"))
                    unit = (el.get("unit") or "").lower()
                    if v is not None and field == "weight_kg" and unit == "lb":
                        v = v * Decimal("0.45359237")
                    if v is not None and field == "steps":
                        _store(days, t_end.date(), field, v, add=True)
                    elif v is not None:
                        _store(days, t_end.date(), field, v)
            el.clear()
    except DefusedXmlException:
        raise ImportError_("This file uses XML features an Apple Health export never uses. It was not read.")
    except Exception as e:                 # a broken or cut-off file: say so, in plain words
        if isinstance(e, ImportError_):
            raise
        raise ImportError_("The export could not be read (the file looks damaged or incomplete).")
    return _finish(days, today)


def summary(days):
    """{field: number of days with a value}, and the first and last day."""
    counts = {f: sum(1 for v in days.values() if f in v) for f in FIELDS}
    return {"counts": counts, "first": min(days) if days else None, "last": max(days) if days else None, "days": len(days)}
