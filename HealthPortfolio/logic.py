"""Pure helper functions: no Flask, no database.

Everything here can be tested on its own (see tests/test_logic.py), which keeps
app.py focused on routes and SQL.
"""
import copy
import math
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

# ---------------------------------------------------------------- numbers

def to_dec(x):
    """Turn whatever MySQL gives back (Decimal, float, int, str) into a Decimal.

    Mixing Decimal and float raises TypeError in Python, so every number that
    takes part in a calculation goes through here first.
    """
    if x is None:
        return None
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x))


def fmt_num(x, places=None):
    """Show a number without trailing zeros; thousands separators from 10,000."""
    if x is None or x == "":
        return "—"
    d = to_dec(x)
    if places is not None:
        d = d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    s = f"{d:f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s in ("-0", ""):
        s = "0"
    whole, _, frac = s.partition(".")
    sign = "-" if whole.startswith("-") else ""
    whole = whole.lstrip("-")
    if len(whole) >= 5:
        whole = f"{int(whole):,}"
    return sign + whole + ("." + frac if frac else "")


PLAIN_NUMBER_RE = re.compile(r"[0-9]+(\.[0-9]*)?|\.[0-9]+")
THOUSANDS_RE = re.compile(r"[0-9]{1,3}(,[0-9]{3})+(\.[0-9]*)?")


def clean_number(text):
    """Strip spaces and thousands commas. Returns (text, error_hint).

    "1,500" is fifteen hundred, but "5,4" is a decimal comma (5.4 in many
    countries): simply removing the comma would turn it into 54, so it is refused.
    Only plain ASCII digits are accepted (no 1e5, no +5, no other scripts' digits).
    """
    text = (text or "").strip().replace(" ", "")
    if "," in text:
        if not THOUSANDS_RE.fullmatch(text):
            return None, "use a dot for decimals (5.4, not 5,4)"
        text = text.replace(",", "")
    if text and not PLAIN_NUMBER_RE.fullmatch(text):
        return None, None
    return text, None


def parse_decimal(text, label, low, high, places=2, required=False):
    """Read an optional decimal from a form. Returns (value, error)."""
    if len((text or "").strip()) > 20:
        return None, f"{label} must be a number."
    if re.fullmatch(r"-[0-9.,]+", (text or "").strip()):
        return None, f"{label} must be between {fmt_num(low)} and {fmt_num(high)}."
    text, hint = clean_number(text)
    if text is None:
        return None, f"{label} must be a number" + (f": {hint}." if hint else ".")
    if text == "":
        return None, (f"{label} is required." if required else None)
    try:
        v = Decimal(text)
    except InvalidOperation:
        return None, f"{label} must be a number."
    if not v.is_finite():
        return None, f"{label} must be a number."
    if v < low or v > high:   # check before rounding: rounding 1e999 would fail
        return None, f"{label} must be between {fmt_num(low)} and {fmt_num(high)}."
    v = v.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    if v < low or v > high:
        return None, f"{label} must be between {fmt_num(low)} and {fmt_num(high)}."
    return v, None


def parse_int(text, label, low, high, required=False):
    """Read an optional whole number from a form. Returns (value, error)."""
    text = (text or "").strip()
    if "," in text:
        if not re.fullmatch(r"[0-9]{1,3}(,[0-9]{3})+", text):
            return None, f"{label} must be a whole number."
        text = text.replace(",", "")
    if text == "":
        return None, (f"{label} is required." if required else None)
    if not re.fullmatch(r"[0-9]+", text):
        return None, f"{label} must be a whole number."
    v = int(text)
    if v < low or v > high:
        return None, f"{label} must be between {fmt_num(low)} and {fmt_num(high)}."
    return v, None


def parse_date(text, label="Date"):
    """Read a YYYY-MM-DD date. Returns (date, error)."""
    try:
        return date.fromisoformat((text or "").strip()), None
    except ValueError:
        return None, f"Please enter a valid {label.lower()}."

# ---------------------------------------------------------------- people

def calc_age(dob, on_date):
    return on_date.year - dob.year - ((on_date.month, on_date.day) < (dob.month, dob.day))


USERNAME_RE = re.compile(r"[A-Za-z0-9._-]{3,30}")
GENDERS = ("MALE", "FEMALE", "OTHER")
ACTIVITY_LEVELS = ("Sedentary", "Light", "Moderate", "Active")
MIN_AGE, MAX_AGE = 18, 120


def check_username(username):
    if not USERNAME_RE.fullmatch(username):
        return "Username must be 3 to 30 characters: letters, numbers, dot, dash or underscore."
    return None


def check_password(password, username=""):
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if len(password) > 128:
        return "Password must be 128 characters or fewer."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one number."
    if username and password.lower() == username.lower():
        return "Password must not be the same as your username."
    return None


def check_dob(dob, today=None):
    today = today or date.today()
    if dob > today:
        return "Date of birth cannot be in the future."
    age = calc_age(dob, today)
    if age < MIN_AGE:
        return f"You must be at least {MIN_AGE} to register (the reference ranges are for adults)."
    if age > MAX_AGE:
        return "Please enter a valid date of birth."
    return None


def body_metrics(height_text, weight_text):
    """Validate optional height (cm) and weight (kg). Returns (height, weight, error)."""
    height, err = parse_decimal(height_text, "Height", Decimal(100), Decimal(250), places=1)
    if err:
        return None, None, err
    weight, err = parse_decimal(weight_text, "Weight", Decimal(25), Decimal(350), places=1)
    if err:
        return None, None, err
    if height and weight:
        b = bmi(height, weight)
        if b is None or not 10 <= b[0] <= 90:
            return None, None, "Height and weight do not look right together. Please check both."
    return height, weight, None


def bmi(height_cm, weight_kg):
    """Returns (bmi, label, css_class) or None."""
    if not height_cm or not weight_kg:
        return None
    h = float(height_cm) / 100
    if h <= 0:
        return None
    value = round(float(weight_kg) / (h * h), 1)
    if value < 18.5:
        return value, "Underweight", "LOW"
    if value < 25:
        return value, "Healthy range", "NORMAL"
    if value < 30:
        return value, "Overweight", "HIGH"
    return value, "Obese range", "HIGH"

# ---------------------------------------------------------------- reference ranges

def pick_range(rows, gender, age):
    """Choose the reference range for one test.

    rows: every reference_ranges row for that test.
    A row for the user's own gender wins over an ALL row. Users with gender
    OTHER have no own-gender rows, so when a test only has MALE and FEMALE rows
    they get the combined range (lowest minimum to highest maximum) and the
    result is marked "combined" so the page can say so.
    Returns (low, high, combined) or None.
    """
    fits = [r for r in rows if r["age_min"] <= age <= r["age_max"]]
    own = [r for r in fits if r["applicable_gender"] == gender]
    if own:
        r = own[0]
        return to_dec(r["minimum_value"]), to_dec(r["maximum_value"]), False
    common = [r for r in fits if r["applicable_gender"] == "ALL"]
    if common:
        r = common[0]
        return to_dec(r["minimum_value"]), to_dec(r["maximum_value"]), False
    if gender == "OTHER":
        both = [r for r in fits if r["applicable_gender"] in ("MALE", "FEMALE")]
        if both:
            mins = [to_dec(r["minimum_value"]) for r in both]
            maxs = [to_dec(r["maximum_value"]) for r in both]
            low = None if None in mins else min(mins)
            high = None if None in maxs else max(maxs)
            return low, high, True
    return None


def classify(value, rng):
    """Returns (status, low, high, combined). Status is LOW, NORMAL, HIGH or NO RANGE."""
    if rng is None:
        return "NO RANGE", None, None, False
    low, high, combined = rng
    value = to_dec(value)
    if low is not None and value < low:
        return "LOW", low, high, combined
    if high is not None and value > high:
        return "HIGH", low, high, combined
    return "NORMAL", low, high, combined


def range_text(low, high):
    """'70 – 99', '≥ 4' or '≤ 199.9'. A minimum of 0 is shown as no minimum."""
    if low is not None and low == 0:
        low = None
    if low is None and high is None:
        return "—"
    if low is None:
        return f"≤ {fmt_num(high)}"
    if high is None:
        return f"≥ {fmt_num(low)}"
    return f"{fmt_num(low)} – {fmt_num(high)}"


def severity(status, value, low, high, band_level=None):
    """HIGH when the value is 25% or more beyond the limit it crossed, else MEDIUM.
    A value in a borderline band (e.g. prediabetes) is always MEDIUM."""
    if band_level == "BORDER":
        return "MEDIUM"
    bound = to_dec(low if status == "LOW" else high)
    value = to_dec(value)
    if bound is not None and bound != 0 and abs(value - bound) / abs(bound) >= Decimal("0.25"):
        return "HIGH"
    return "MEDIUM"


def alert_message(test_name, unit, status, value, low, high, band_label=None):
    word = "below" if status == "LOW" else "above"
    msg = (f"{test_name} is {status}: {fmt_num(value)} {unit}, {word} the reference range "
           f"({range_text(low, high)} {unit}).")
    if band_label:
        msg += f" {band_label}."
    return msg

# ---------------------------------------------------------------- borderline bands

# Above the reference range, some tests have a recognised "borderline" zone
# before the clearly high zone (ADA for glucose and HbA1c, ACC/AHA for systolic
# blood pressure, NCEP ATP III for cholesterol and triglycerides).
# test_id: [(from value, label, level)], lowest first. Used only for HIGH results.
BANDS = {
    3: [(Decimal(121), "Elevated blood pressure (121–129)", "BORDER"),
        (Decimal(130), "In the high blood pressure range (130 or more)", "HIGH")],
    5: [(Decimal(100), "In the prediabetes range (100–125)", "BORDER"),
        (Decimal(126), "In the diabetes range (126 or more)", "HIGH")],
    6: [(Decimal("5.7"), "In the prediabetes range (5.7–6.4%)", "BORDER"),
        (Decimal("6.5"), "In the diabetes range (6.5% or more)", "HIGH")],
    32: [(Decimal(200), "Borderline high (200–239)", "BORDER"),
         (Decimal(240), "High (240 or more)", "HIGH")],
    34: [(Decimal(100), "Above optimal to borderline (100–159)", "BORDER"),
         (Decimal(160), "High (160 or more)", "HIGH")],
    35: [(Decimal(150), "Borderline high (150–199)", "BORDER"),
         (Decimal(200), "High (200 or more)", "HIGH")],
}


def band_for(test_id, value, status):
    """(label, level) for a HIGH result of a test with bands, else None.
    level is BORDER or HIGH. A HIGH value below the first band (e.g. systolic
    120.5) counts as the first band."""
    bands = BANDS.get(test_id)
    if status != "HIGH" or not bands:
        return None
    value = to_dec(value)
    chosen = bands[0]
    for b in bands:
        if value >= b[0]:
            chosen = b
    return chosen[1], chosen[2]

# ---------------------------------------------------------------- value sanity checks

# Values outside these limits are impossible for a living adult, so they are
# almost always a typing or unit mistake. They are refused with a hint.
HARD_LIMITS = {
    1: (Decimal(25), Decimal(45), "Enter body temperature in °C. °F to °C: (°F − 32) × 5 ÷ 9, so 98.6 °F = 37 °C."),
    2: (Decimal(20), Decimal(250), "Resting heart rate is beats per minute, usually 40 to 120."),
    3: (Decimal(50), Decimal(300), "Systolic is the top number of a blood pressure reading (e.g. 120 in 120/80)."),
    4: (Decimal(20), Decimal(200), "Diastolic is the bottom number of a blood pressure reading (e.g. 80 in 120/80)."),
    6: (Decimal(2), Decimal(25), "HbA1c must be in %. From mmol/mol: % = mmol/mol ÷ 10.93 + 2.15 (48 mmol/mol ≈ 6.5%)."),
    11: (Decimal(5), Decimal(80), "Hematocrit must be in %. A value like 0.42 means 42%."),
}

# Shown with the "far outside the usual range" warning, to help with units.
UNIT_TIPS = {
    5: "If your report is in mmol/L, multiply by 18 (5.5 mmol/L ≈ 99 mg/dL).",
    7: "If your report is in g/L, divide by 10 (140 g/L = 14 g/dL).",
    9: "If your report says ×10³/µL or ×10⁹/L (e.g. 7.2), multiply by 1,000 (7.2 → 7,200).",
    10: "If your report says ×10³/µL or ×10⁹/L (e.g. 250), multiply by 1,000 (250 → 250,000).",
    25: "If your report is in mmol/L, multiply by 4 (2.4 mmol/L ≈ 9.6 mg/dL).",
    32: "If your report is in mmol/L, multiply by 38.67 (5.2 mmol/L ≈ 201 mg/dL).",
    33: "If your report is in mmol/L, multiply by 38.67 (1.3 mmol/L ≈ 50 mg/dL).",
    34: "If your report is in mmol/L, multiply by 38.67 (2.6 mmol/L ≈ 100 mg/dL).",
    35: "If your report is in mmol/L, multiply by 88.57 (1.7 mmol/L ≈ 150 mg/dL).",
    22: "If your report is in nmol/L, divide by 2.5 (75 nmol/L = 30 ng/mL).",
    36: "If your report is in µmol/L, divide by 88.4 (88 µmol/L ≈ 1.0 mg/dL).",
    38: "If your report shows Urea in mg/dL, divide by 2.14 to get BUN (30 mg/dL urea ≈ 14 mg/dL BUN).",
    39: "If your report is in mg/mmol, multiply by 8.84 (3 mg/mmol ≈ 27 mg/g).",
    40: "If your report is in µmol/L, divide by 59.5 (360 µmol/L ≈ 6 mg/dL).",
    43: "If your report is in µmol/L, divide by 17.1 (17 µmol/L ≈ 1 mg/dL).",
    44: "If your report is in g/L, divide by 10 (40 g/L = 4 g/dL).",
    47: "If your report is in pmol/L, divide by 12.87 (15 pmol/L ≈ 1.2 ng/dL).",
    48: "If your report is in mg/dL, multiply by 10 (0.5 mg/dL = 5 mg/L).",
}

# Lipid ranges start at 0, so "far below the minimum" can not catch mmol/L
# values. These are suspiciously low values in mg/dL.
SOFT_MIN = {32: Decimal(50), 33: Decimal(10), 34: Decimal(15), 35: Decimal(20)}

MAX_VALUE = Decimal(10_000_000)


def hard_limit_error(test_id, value):
    lim = HARD_LIMITS.get(test_id)
    if lim and not lim[0] <= value <= lim[1]:
        return f"That value is not possible for this test ({fmt_num(lim[0])} to {fmt_num(lim[1])} allowed). {lim[2]}"
    return None


def unit_warning(test_id, value, low, high):
    """A soft warning when a value is wildly outside its range (likely wrong unit)."""
    value, low, high = to_dec(value), to_dec(low), to_dec(high)
    far = ((low is not None and low > 0 and value < low / 5)
           or (high is not None and value > high * 5)
           or (test_id in SOFT_MIN and value < SOFT_MIN[test_id]))
    if not far:
        return None
    tip = UNIT_TIPS.get(test_id, "Check the unit on your lab report.")
    return f"{fmt_num(value)} is far outside the usual range for this test. {tip}"

# ---------------------------------------------------------------- trends and charts

def add_changes(rows, key="val"):
    """rows sorted oldest first. Adds change, pct and trend (First/Up/Down/Same)."""
    prev = None
    for r in rows:
        if prev is None:
            r["change"], r["pct"], r["trend"] = None, None, "First"
        else:
            cur_v, prev_v = to_dec(r[key]), to_dec(prev[key])
            diff = cur_v - prev_v
            r["change"] = diff
            r["pct"] = round(float(diff / prev_v * 100), 1) if prev_v else None
            r["trend"] = "Up" if diff > 0 else ("Down" if diff < 0 else "Same")
        prev = r
    return rows


def _nice_step(span, target=4):
    """A round step (1, 2, 2.5 or 5 times a power of ten) for about `target` ticks."""
    raw = span / target
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def sparkline(values, width=120, height=28):
    """'x,y x,y ...' for a tiny SVG trend line of values (oldest first), or None for fewer than 2."""
    vals = [float(v) for v in values]
    if len(vals) < 2:
        return None
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    step = (width - 4) / (len(vals) - 1)
    return " ".join(f"{2 + i * step:.1f},{height - 3 - (v - lo) / span * (height - 6):.1f}" for i, v in enumerate(vals))


def build_chart(points, low=None, high=None, width=720, height=240):
    """Coordinates for a small SVG line chart.

    points: list of (date, value, css_class) sorted oldest first.
    low/high: reference range (or a lifestyle target) drawn as a shaded band.
    Returns None when there is nothing to draw.
    """
    if not points:
        return None
    left, right, top, bottom = 56, 16, 14, 30
    pw, ph = width - left - right, height - top - bottom

    vals = [float(v) for _, v, _ in points]
    lo_f = None if low is None else float(low)
    hi_f = None if high is None else float(high)
    v_min = min(vals + ([lo_f] if lo_f is not None else []))
    v_max = max(vals + ([hi_f] if hi_f is not None else []))
    if v_max == v_min:
        pad = abs(v_max) * 0.1 or 1
        v_min, v_max = v_min - pad, v_max + pad
    margin = (v_max - v_min) * 0.1
    v_min, v_max = v_min - margin, v_max + margin
    if v_min < 0 <= min(vals):
        v_min = 0.0

    def y(v):
        return round(top + (v_max - v) / (v_max - v_min) * ph, 1)

    d0, d1 = points[0][0], points[-1][0]
    days = (d1 - d0).days

    def x(d):
        if days == 0:
            return round(left + pw / 2, 1) if len(points) == 1 else None
        return round(left + (d - d0).days / days * pw, 1)

    dots = []
    for i, (d, v, cls) in enumerate(points):
        px = x(d)
        if px is None:  # several points on one day: spread them evenly
            px = round(left + (i / (len(points) - 1)) * pw, 1)
        dots.append({"x": px, "y": y(float(v)), "cls": cls, "label": f"{d.isoformat()}: {fmt_num(v)}"})

    band = None
    if lo_f is not None or hi_f is not None:
        y_top = top if hi_f is None else max(top, y(hi_f))
        y_bot = top + ph if lo_f is None else min(top + ph, y(lo_f))
        if y_bot > y_top:
            band = {"y": y_top, "h": round(y_bot - y_top, 1)}

    step = _nice_step(v_max - v_min)
    first_tick = math.ceil(v_min / step - 1e-9) * step
    yticks = []
    t = first_tick
    while t < v_max and len(yticks) < 8:
        yticks.append({"y": y(t), "label": fmt_num(round(t, 6))})
        t += step

    xticks = [{"x": dots[0]["x"], "label": d0.strftime("%d %b %Y"), "anchor": "start"}]
    if len(points) > 1 and days > 0:
        xticks[0]["x"] = left
        xticks.append({"x": left + pw, "label": d1.strftime("%d %b %Y"), "anchor": "end"})
    else:
        xticks[0]["anchor"] = "middle"

    return {
        "width": width, "height": height, "left": left, "right": left + pw,
        "top": top, "bottom": top + ph,
        "line": " ".join(f"{p['x']},{p['y']}" for p in dots),
        "dots": dots, "band": band, "yticks": yticks, "xticks": xticks,
    }

# ---------------------------------------------------------------- lifestyle

# The keys are the only column names allowed into the History SQL (a whitelist).
# Targets are general adult guidelines, not personal advice.
# kind: "min" = at least target; "max" = at most target_max; "range" = between both.
# Weight, waist and alcohol targets are set per person by lifestyle_metrics_for().
LIFESTYLE_METRICS = {
    "sleep_hours": {"label": "Sleep", "unit": "hours", "short": "h", "kind": "range", "places": 1,
                    "target": Decimal(7), "target_max": Decimal(9), "goal": "7–9 hours", "high_state": "above"},
    "exercise_minutes": {"label": "Exercise", "unit": "minutes", "short": "min", "kind": "min", "places": 0,
                         "target": Decimal(30), "target_max": None, "goal": "30+ minutes"},
    "water_liters": {"label": "Water", "unit": "litres", "short": "L", "kind": "min", "places": 1,
                     "target": Decimal(2), "target_max": None, "goal": "2+ litres"},
    "steps": {"label": "Steps", "unit": "steps", "short": "steps", "kind": "min", "places": 0,
              "target": Decimal(7000), "target_max": None, "goal": "7,000+ steps"},
    "weight_kg": {"label": "Weight", "unit": "kg", "short": "kg", "kind": "range", "places": 1,
                  "target": None, "target_max": None, "goal": "add your height for a healthy range",
                  "high_state": "over", "optional": True},
    "waist_cm": {"label": "Waist", "unit": "cm", "short": "cm", "kind": "max", "places": 1,
                 "target": None, "target_max": Decimal(90), "goal": "under 90 cm", "optional": True},
    "cigarettes": {"label": "Cigarettes", "unit": "cigarettes", "short": "", "kind": "max", "places": 1,
                   "target": None, "target_max": Decimal(0), "goal": "none", "optional": True},
    "alcohol_drinks": {"label": "Alcohol", "unit": "drinks", "short": "drinks", "kind": "max", "places": 1,
                       "target": None, "target_max": Decimal(2), "goal": "none is safest; at most 2", "optional": True},
}
CORE_METRICS = ("sleep_hours", "exercise_minutes", "water_liters", "steps")


def healthy_weight(height_cm):
    """(low, high) kg for a BMI of 18.5 to 24.9, or None without a height."""
    if not height_cm:
        return None
    h2 = (to_dec(height_cm) / 100) ** 2
    return (h2 * Decimal("18.5")).quantize(Decimal("0.1")), (h2 * Decimal("24.9")).quantize(Decimal("0.1"))


def lifestyle_metrics_for(height_cm, gender):
    """LIFESTYLE_METRICS with this person's own weight, waist and alcohol targets.

    Waist: IDF cut-offs for South Asian adults (men under 90 cm, women under 80 cm).
    Alcohol: at most 2 standard drinks a day for men and 1 for women; none is safest.
    Gender OTHER gets the wider limit of the two, as with the combined lab ranges.
    """
    m = copy.deepcopy(LIFESTYLE_METRICS)
    hw = healthy_weight(height_cm)
    if hw:
        m["weight_kg"]["target"], m["weight_kg"]["target_max"] = hw
        m["weight_kg"]["goal"] = f"{fmt_num(hw[0])}–{fmt_num(hw[1])} kg (BMI 18.5–24.9)"
    if gender == "FEMALE":
        m["waist_cm"]["target_max"], m["waist_cm"]["goal"] = Decimal(80), "under 80 cm"
        m["alcohol_drinks"]["target_max"], m["alcohol_drinks"]["goal"] = Decimal(1), "none is safest; at most 1"
    return m


def lifestyle_state(m, v):
    """ok / below / above / over, or None when there is no value or no target."""
    if v is None:
        return None
    v = to_dec(v)
    if m["kind"] == "max":
        return "ok" if v <= m["target_max"] else "over"
    if m["target"] is None:
        return None
    if v < m["target"]:
        return "below"
    if m["kind"] == "range" and m["target_max"] is not None and v > m["target_max"]:
        return m.get("high_state", "above")
    return "ok"


def lifestyle_pct(m, v):
    """How full the progress bar is, 0 to 100 in steps of 5."""
    if v is None:
        return 0
    v = to_dec(v)
    if m["kind"] == "max":
        top = m["target_max"]
        pct = 100 if not top else min(100, v / top * 100)
        if not top and v == 0:
            pct = 0
    elif m["kind"] == "range" and m["target_max"]:
        pct = min(100, v / m["target_max"] * 100)
    elif m["target"]:
        pct = min(100, v / m["target"] * 100)
    else:
        return 0
    return int(round(float(pct) / 5) * 5)


def parse_lifestyle(form):
    """Returns (values dict, error). Every value is optional."""
    sleep, e1 = parse_decimal(form.get("sleep_hours"), "Sleep", Decimal(0), Decimal(24), places=2)
    exercise, e2 = parse_int(form.get("exercise_minutes"), "Exercise minutes", 0, 1440)
    water, e3 = parse_decimal(form.get("water_liters"), "Water", Decimal(0), Decimal(15), places=1)
    steps, e4 = parse_int(form.get("steps"), "Steps", 0, 150000)
    weight, e5 = parse_decimal(form.get("weight_kg"), "Weight", Decimal(25), Decimal(350), places=1)
    waist, e6 = parse_decimal(form.get("waist_cm"), "Waist", Decimal(40), Decimal(250), places=1)
    cigs, e7 = parse_int(form.get("cigarettes"), "Cigarettes", 0, 200)
    alcohol, e8 = parse_decimal(form.get("alcohol_drinks"), "Alcohol", Decimal(0), Decimal(50), places=1)
    error = e1 or e2 or e3 or e4 or e5 or e6 or e7 or e8
    if not error and sleep is not None and exercise is not None and sleep * 60 + exercise > 1440:
        error = "Sleep and exercise together cannot be more than 24 hours."
    values = {"sleep_hours": sleep, "exercise_minutes": exercise, "water_liters": water, "steps": steps,
              "weight_kg": weight, "waist_cm": waist, "cigarettes": cigs, "alcohol_drinks": alcohol}
    return values, error

# ---------------------------------------------------------------- health record

BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
SMOKING_STATUSES = ("NEVER", "FORMER", "CURRENT")
ALLERGY_SEVERITIES = ("MILD", "MODERATE", "SEVERE")
MED_KINDS = ("MEDICINE", "SUPPLEMENT")

# Words that mark a condition, matched anywhere in the name (lower case).
# Short abbreviations must be whole words, so "bp" does not match "bypass".
CONDITION_WORDS = {
    "diabetes": (["diabet", "high sugar", "blood sugar"], ["dm", "t2dm", "t1dm", "sugar"]),
    "hypertension": (["hypertension", "high blood pressure"], ["bp", "htn"]),
    "kidney": (["kidney", "renal", "nephro"], ["ckd"]),
    "heart": (["heart", "coronary", "cardiac", "angina", "stroke", "myocard"], ["cad", "mi"]),
    "lung": (["asthma", "copd", "lung", "bronch", "emphysema"], []),
    "thyroid": (["thyroid"], []),
}

# Common blood pressure medicines, to tell whether blood pressure is treated.
BP_MEDICINES = ("amlodipine", "telmisartan", "losartan", "olmesartan", "valsartan", "irbesartan",
                "ramipril", "enalapril", "lisinopril", "perindopril", "metoprolol", "atenolol", "bisoprolol",
                "nebivolol", "carvedilol", "hydrochlorothiazide", "chlorthalidone", "indapamide", "cilnidipine",
                "nifedipine", "prazosin", "spironolactone")


def _has_word(text, word):
    return re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", text) is not None


def condition_flags(names):
    """Which known groups a list of condition names belongs to, e.g. {"diabetes", "heart"}."""
    flags = set()
    for name in names:
        # "prediabetes" is not diabetes: take it out before matching
        t = re.sub(r"pre[- ]?diabet\w*", " ", (name or "").lower())
        for flag, (parts, words) in CONDITION_WORDS.items():
            if any(p in t for p in parts) or any(_has_word(t, w) for w in words):
                flags.add(flag)
    return flags


def is_bp_medicine(name, reason):
    """True if a medicine is for blood pressure (by its stated reason or a common drug name)."""
    t = f"{name or ''} {reason or ''}".lower()
    return (bool(condition_flags([reason or ""]) & {"hypertension"})
            or any(drug in t for drug in BP_MEDICINES))


def clean_text(text, limit):
    """Tidy a free-text form value: single spaces, cut to the column size, None if empty."""
    return " ".join((text or "").split())[:limit] or None

# ---------------------------------------------------------------- calculated values

def egfr_ckd_epi_2021(creatinine, age, gender):
    """Estimated GFR (mL/min/1.73m²) from serum creatinine in mg/dL, with the
    race-free CKD-EPI 2021 equation (Inker et al., NEJM 2021). None for gender OTHER."""
    if gender not in ("MALE", "FEMALE") or not creatinine or age < 18:
        return None
    female = gender == "FEMALE"
    k, a = (0.7, -0.241) if female else (0.9, -0.302)
    r = float(creatinine) / k
    e = 142 * min(r, 1) ** a * max(r, 1) ** -1.200 * 0.9938 ** age
    return round(e * (1.012 if female else 1))


# D'Agostino et al., "General cardiovascular risk profile for use in primary care:
# the Framingham Heart Study", Circulation 2008. 10-year risk of any cardiovascular
# event, for people aged 30 to 74 without heart disease.
FRAMINGHAM = {
    "MALE": {"age": 3.06117, "tc": 1.12370, "hdl": -0.93263, "sbp": 1.93303, "sbp_treated": 1.99881,
             "smoker": 0.65451, "diabetes": 0.57367, "mean": 23.9802, "s0": 0.88936},
    "FEMALE": {"age": 2.32888, "tc": 1.20904, "hdl": -0.70833, "sbp": 2.76157, "sbp_treated": 2.82263,
               "smoker": 0.52873, "diabetes": 0.69154, "mean": 26.1931, "s0": 0.95012},
}
RISK_AGES = (30, 74)


def heart_risk(age, gender, total_chol, hdl, systolic, bp_treated, smoker, diabetic):
    """10-year cardiovascular risk in %, rounded to 0.1, or None if it cannot be worked out."""
    c = FRAMINGHAM.get(gender)
    if c is None or not RISK_AGES[0] <= age <= RISK_AGES[1] or not (total_chol and hdl and systolic):
        return None
    x = (c["age"] * math.log(age) + c["tc"] * math.log(float(total_chol)) + c["hdl"] * math.log(float(hdl))
         + c["sbp_treated" if bp_treated else "sbp"] * math.log(float(systolic))
         + (c["smoker"] if smoker else 0) + (c["diabetes"] if diabetic else 0))
    risk = 1 - c["s0"] ** math.exp(x - c["mean"])
    return round(risk * 100, 1)


def risk_level(percent):
    """Framingham categories: under 10% low, 10–19.9% intermediate, 20% or more high."""
    if percent is None:
        return None
    return "low" if percent < 10 else ("intermediate" if percent < 20 else "high")

# ---------------------------------------------------------------- check-ups

# Check-ups the app knows. "tests" link a check to lab results; the others are
# marked as done by hand. Intervals follow common adult guidance (USPSTF, ADA,
# WHO, and India's national NCD screening programme) and are decided in checkup_plan().
CHECKS = {
    "bp": {"name": "Blood pressure check", "tests": [3, 4]},
    "glucose": {"name": "Diabetes screening (fasting glucose or HbA1c)", "tests": [5, 6]},
    "lipids": {"name": "Cholesterol (lipid profile)", "tests": [32, 33, 34, 35]},
    "kidney": {"name": "Kidney check (creatinine, eGFR, urine albumin)", "tests": [36, 37, 39]},
    "eyes": {"name": "Eye examination", "tests": []},
    "dental": {"name": "Dental check-up", "tests": []},
    "cervical": {"name": "Cervical cancer screening (Pap or HPV test)", "tests": []},
    "breast": {"name": "Breast cancer screening (mammogram)", "tests": []},
    "colorectal": {"name": "Bowel cancer screening (stool test or colonoscopy)", "tests": []},
    "lung": {"name": "Lung cancer screening (low-dose CT)", "tests": []},
    "bone": {"name": "Bone density scan", "tests": []},
    "tetanus": {"name": "Tetanus–diphtheria booster", "tests": []},
    "flu": {"name": "Flu vaccine", "tests": []},
}
GROUPED_TESTS = {tid for c in CHECKS.values() for tid in c["tests"]} | {38}
SOON_DAYS = 60


def _every(days):
    if days is None:
        return "once"
    if days < 365:
        months = round(days / 30.4)
        return "every month" if months == 1 else f"every {months} months"
    years = round(days / 365.25)
    return "every year" if years == 1 else f"every {years} years"


def checkup_plan(age, gender, today, last_tests, done, flags, smoking=None, bmi_value=None, test_names=None):
    """What is due, and when.

    last_tests: {test_id: (date, status)} for the newest result of each test; status is LOW,
                NORMAL, HIGH or NO RANGE, or BORDER for a HIGH result in a borderline band.
    done:       {check_key: (done_on, next_due or None)} for the newest "done" mark of each check.
    flags:      condition groups from condition_flags().
    Returns a list of dicts sorted overdue first:
      key, name, why, every, last, due, state (overdue / missing / soon / ok), lab (bool), tests.
    """
    items = []

    def add(key, why, days, name=None, tests=None):
        c = CHECKS.get(key, {"tests": tests or []})
        dates = [last_tests[t][0] for t in c["tests"] if t in last_tests]
        mark = done.get(key)
        if mark:
            dates.append(mark[0])
        last = max(dates) if dates else None
        due = None
        if mark and mark[1] and mark[0] == last:
            due = mark[1]                       # the doctor's own date wins
        elif last and days:
            due = last + timedelta(days=days)
        if last is None:
            state = "missing"
        elif due is None:
            state = "ok"
        elif due < today:
            state = "overdue"
        elif due <= today + timedelta(days=SOON_DAYS):
            state = "soon"
        else:
            state = "ok"
        items.append({"key": key, "name": name or c["name"], "why": why, "every": _every(days),
                      "last": last, "due": due, "state": state, "lab": bool(c["tests"]), "tests": c["tests"]})

    def status(*tids):
        return [last_tests[t][1] for t in tids if t in last_tests]

    female = gender == "FEMALE"
    overweight = bmi_value is not None and bmi_value >= 23     # Asian BMI cut-off used by ADA and India
    diabetes, hyper = "diabetes" in flags, "hypertension" in flags

    # blood pressure
    if hyper:
        add("bp", "You have high blood pressure: check it at least every 3 months, more often at home.", 91)
    elif "HIGH" in status(3, 4):
        add("bp", "Your last reading was high. Repeat it within a month to see if it stays high.", 30)
    elif "BORDER" in status(3, 4):
        add("bp", "Your last reading was slightly raised (elevated): check again in about 6 months.", 182)
    elif age >= 40 or overweight:
        add("bp", "Recommended every year from age 40, or if you are overweight.", 365)
    else:
        add("bp", "Recommended every 3 years for adults under 40 with normal readings.", 1096)

    # diabetes
    if diabetes:
        add("glucose", "You have diabetes: an HbA1c every 3 months shows how well it is controlled.", 91,
            name="HbA1c for diabetes control")
    elif "HIGH" in status(5, 6):
        add("glucose", "Your last result was in the diabetes range. It needs a repeat test to confirm: see a doctor within a month.", 30)
    elif "BORDER" in status(5, 6):
        add("glucose", "Your last result was in the prediabetes range: repeat every year.", 365)
    elif age >= 35 or overweight:
        add("glucose", "Recommended every 3 years from age 35, or earlier if you are overweight.", 1096)

    # cholesterol
    if age >= 20:
        if diabetes or hyper or "heart" in flags or {"HIGH", "LOW", "BORDER"} & set(status(32, 33, 34, 35)):
            add("lipids", "Check every year because of your results or conditions.", 365)
        else:
            add("lipids", "Recommended every 5 years for adults with normal results.", 1826)

    # kidneys
    if {"HIGH", "LOW"} & set(status(36, 37, 38, 39)):
        add("kidney", "Your last kidney result was outside its range: repeat in about 3 months.", 91)
    elif diabetes or hyper or "kidney" in flags:
        add("kidney", "Diabetes and high blood pressure can harm the kidneys: check every year.", 365)

    # eyes, teeth
    if diabetes:
        add("eyes", "Diabetes can harm the eyes without symptoms: a dilated eye exam every year.", 365)
    elif age >= 40:
        add("eyes", "An eye check every 2 years from 40 catches glaucoma and vision changes.", 730)
    add("dental", "A dental check-up every year.", 365)

    # cancer screening
    if female and 25 <= age <= 65:
        add("cervical", "Women 25–65: every 3 years with a Pap test (every 5 with an HPV test; set the next date when you mark it done).", 1096)
    if female and 40 <= age <= 74:
        add("breast", "Women 40–74: a mammogram every 2 years.", 730)
    if 45 <= age <= 75:
        add("colorectal", "Adults 45–75: a stool test every year, or a colonoscopy every 10 years (set the next date when you mark it done).", 365)
    if 50 <= age <= 80 and smoking in ("CURRENT", "FORMER"):
        add("lung", "Adults 50–80 who smoked about a pack a day for 20 years, and smoke now or quit in the last 15 years: every year.", 365)
    if female and age >= 65:
        add("bone", "Women 65 and over: a bone density scan; your doctor decides on repeats.", None)

    # vaccines
    add("tetanus", "Every adult: a tetanus–diphtheria booster every 10 years.", 3653)
    if age >= 65 or flags & {"diabetes", "heart", "lung", "kidney"}:
        add("flu", "Recommended every year from 65, or with diabetes, heart, lung or kidney disease.", 365)

    # repeat any other test whose newest result is outside its range
    for tid, (d, st) in sorted(last_tests.items()):
        if st in ("LOW", "HIGH") and tid not in GROUPED_TESTS:
            name = (test_names or {}).get(tid, f"test {tid}")
            add(f"retest-{tid}", f"Your last result was {st.lower()}. A repeat after about 3 months shows whether it has changed.",
                91, name=f"Repeat {name}", tests=[tid])

    order = {"overdue": 0, "missing": 1, "soon": 2, "ok": 3}
    items.sort(key=lambda i: (order[i["state"]], i["due"] or today))
    return items
