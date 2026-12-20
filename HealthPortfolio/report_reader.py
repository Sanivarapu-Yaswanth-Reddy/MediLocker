"""Read test results out of the text of a lab report (a PDF, or text pasted from a lab's website).

No Flask and no database, so it can be tested on its own (tests/test_report_reader.py).

How it works: the report is read line by line. On each line it looks for one of the
test names below (the most specific names are tried first, so "HDL Cholesterol" is
never read as "Total Cholesterol"), takes the first number after the name as the
value, and looks at the unit printed after it. If the unit is not the one the app
uses (for example glucose in mmol/L), the value is converted and the note says so.
Nothing is saved here: the values only fill in the lab report form, where the person
checks every one against their paper before saving.
"""
import io
import re
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MAX_PAGES = 20
MAX_TEXT = 200_000

# (test_id, name pattern). Tried in this order; the first one that matches a line wins.
# Patterns are matched on lower-case text. (?<![a-z]) and (?![a-z0-9]) keep short
# names such as "hb" or "ldl" from matching inside other words ("hba1c", "vldl").
W0, W1 = r"(?<![a-z0-9])", r"(?![a-z0-9])"
SEP = r"[\s,\-–:.()]*"
ALIASES = [
    # blood sugar
    (6, rf"{W0}(hb\s?a1c|a1c|glyc(?:at|osyl)ated\s+ha?emoglobin){W1}"),
    (5, rf"{W0}(fasting\s+(?:blood|plasma)\s+(?:sugar|glucose)|(?:blood\s+|plasma\s+)?(?:glucose|sugar){SEP}fasting|fasting\s+glucose|fbs|fpg){W1}"),
    # blood count
    (7, rf"{W0}(ha?emoglobin|hgb|hb){W1}"),
    (8, rf"{W0}(red\s+blood\s+cell\s+count|(?:total\s+)?rbc(?:\s+count)?|erythrocyte\s+count){W1}"),
    (9, rf"{W0}(total\s+leu[ck]ocyte\s+count|white\s+blood\s+cell\s+count|(?:total\s+)?wbc(?:\s+count)?|tlc){W1}"),
    (10, rf"{W0}(platelet\s+count|platelets|plt){W1}"),
    (11, rf"{W0}(ha?ematocrit|pcv|packed\s+cell\s+volume|hct){W1}"),
    # vitals sometimes printed on reports
    (1, rf"{W0}(body\s+)?temperature{W1}"),
    (2, rf"{W0}(pulse(?:\s+rate)?|heart\s+rate){W1}"),
    # vitamins (numbers that belong to the name, such as 25-OH or B12, are inside the pattern)
    (22, rf"{W0}(25[\s\-]*\(?oh\)?[\s\-]*(?:vitamin|vit\.?)\s*d\d?|(?:vitamin|vit\.?)\s*d(?:3|2)?){W1}"),
    (20, rf"{W0}((?:vitamin|vit\.?)\s*b[\s\-]?12|(?:cyano)?cobalamin){W1}"),
    (19, rf"{W0}(folate|folic\s+acid|(?:vitamin|vit\.?)\s*b[\s\-]?9){W1}"),
    (17, rf"{W0}((?:vitamin|vit\.?)\s*b[\s\-]?6|pyridox(?:ine|al(?:\s+phosphate)?)){W1}"),
    (13, rf"{W0}((?:vitamin|vit\.?)\s*b[\s\-]?1|thiamine?){W1}"),
    (14, rf"{W0}((?:vitamin|vit\.?)\s*b[\s\-]?2|riboflavin){W1}"),
    (15, rf"{W0}((?:vitamin|vit\.?)\s*b[\s\-]?3|niacin(?:amide)?|nicotinamide){W1}"),
    (16, rf"{W0}((?:vitamin|vit\.?)\s*b[\s\-]?5|pantothenic\s+acid){W1}"),
    (18, rf"{W0}((?:vitamin|vit\.?)\s*b[\s\-]?7|biotin){W1}"),
    (12, rf"{W0}((?:vitamin|vit\.?)\s*a|retinol){W1}"),
    (21, rf"{W0}((?:vitamin|vit\.?)\s*c|ascorbic\s+acid){W1}"),
    (23, rf"{W0}((?:vitamin|vit\.?)\s*e|(?:alpha[\s\-]?)?tocopherol){W1}"),
    (24, rf"{W0}((?:vitamin|vit\.?)\s*k\d?|phylloquinone){W1}"),
    # kidney (before minerals: "urine albumin creatinine ratio" must not be read as albumin)
    (39, rf"{W0}((?:urine\s+)?(?:micro)?albumin\s*(?:/|to|-)?\s*creatinine\s+ratio|uacr|acr){W1}"),
    (37, rf"{W0}(e[\s\-]?gfr|estimated\s+gfr|estimated\s+glomerular\s+filtration\s+rate){W1}"),
    (38, rf"{W0}(blood\s+urea\s+nitrogen|bun|urea\s+nitrogen){W1}"),
    (40, rf"{W0}(uric\s+acid){W1}"),
    (36, rf"{W0}((?:serum\s+)?creatinine){W1}"),
    # liver
    (41, rf"{W0}(sgpt|alt|alanine\s+(?:amino)?trans(?:aminase|ferase)){W1}"),
    (42, rf"{W0}(sgot|ast|aspartate\s+(?:amino)?trans(?:aminase|ferase)){W1}"),
    (43, rf"{W0}(total\s+bilirubin|bilirubin{SEP}total|bilirubin){W1}"),
    (45, rf"{W0}(alkaline\s+phosphatase|alp){W1}"),
    (44, rf"{W0}((?:serum\s+)?albumin){W1}"),
    # thyroid and inflammation
    (46, rf"{W0}(tsh|thyroid\s+stimulating\s+hormone){W1}"),
    (47, rf"{W0}(free\s+t4|ft4|free\s+thyroxine){W1}"),
    (48, rf"{W0}(hs[\s\-]?crp|c[\s\-]?reactive\s+protein|crp){W1}"),
    # minerals
    (27, rf"{W0}((?:serum\s+)?ferritin){W1}"),
    (31, rf"{W0}((?:serum\s+)?iron){W1}"),
    (25, rf"{W0}((?:serum\s+|total\s+)?calcium){W1}"),
    (26, rf"{W0}((?:serum\s+)?magnesium){W1}"),
    (28, rf"{W0}((?:serum\s+)?sodium|na\+)(?![a-z0-9])"),
    (29, rf"{W0}((?:serum\s+)?potassium|k\+)(?![a-z0-9])"),
    (30, rf"{W0}((?:serum\s+)?chloride|cl\-)(?![a-z0-9])"),
    # lipids (HDL and LDL before the plain word "cholesterol")
    (33, rf"{W0}(hdl(?:[\s\-]*c(?:holesterol)?)?|high\s+density\s+lipoprotein){W1}"),
    (34, rf"{W0}(ldl(?:[\s\-]*c(?:holesterol)?)?(?:\s*,?\s*(?:direct|calculated))?|low\s+density\s+lipoprotein){W1}"),
    (35, rf"{W0}(triglycerides?|tgl?){W1}"),
    (32, rf"{W0}(total\s+cholesterol|cholesterol{SEP}total|(?:serum\s+)?cholesterol){W1}"),
]
ALIASES = [(tid, re.compile(rx)) for tid, rx in ALIASES]
UREA = re.compile(rf"{W0}(?:blood\s+|serum\s+)?urea{W1}(?!\s+nitrogen)")
BP = re.compile(r"(?<!\d)(\d{2,3})\s*/\s*(\d{2,3})(?!\d)\s*mm\s*hg")

# A line with one of these words is not the plain result of that test.
EXCLUDE = {
    7: r"glyc|a1c|mean\s+corpuscular|mchc?|distribution|urine",
    8: r"nucleated|distribution|rdw|urine|mean",
    9: r"differential|urine",
    5: r"post\s*prandial|\bpp\b|random|average|urine|2\s*h",
    6: r"average\s+glucose|eag",
    22: r"25[\s\-]*\(?oh\)?[\s\-]*vitamin\s*d2(?!\d)",
    36: r"ratio|urine|clearance|kinase|\bcpk\b",
    37: r"\bratio\b",
    43: r"direct|indirect|conjugated|unconjugated",
    44: r"ratio|globulin|urine|micro|creatinine",
    31: r"binding|tibc|uibc|saturation|transferrin",
    25: r"ionised|ionized|urine|phosph",
    28: r"urine",
    29: r"urine",
    30: r"urine",
    33: r"ratio|non[\s\-]*hdl",
    34: r"ratio|vldl|non[\s\-]*hdl",
    32: r"ratio|hdl|ldl|non[\s\-]*hdl",
    35: r"ratio",
    47: r"total\s+t4",
    46: r"receptor|antibod",
    41: r"ratio",
    42: r"ratio",
    48: r"ratio",
    2: r"variability",
}
EXCLUDE = {k: re.compile(v) for k, v in EXCLUDE.items()}
# lines that are never results
SKIP_LINE = re.compile(r"\b(method|methodology|interpretation|note|comment|reference\s+range\s+for|kit|instrument)\s*[:\-]", re.I)

NUMBER = re.compile(r"(?<![a-z0-9.^/])([<>]=?|≤|≥)?\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d.])(?!(?:st|nd|rd|th)\b)")
# numbers that are part of a test's name after it, e.g. "Vitamin D, 25-hydroxy"
NAME_NUMBER = re.compile(r"(?<![\d.])\d+[\s\-]*\(?(?:oh|hydroxy)\)?")

# test_id: [(unit pattern, factor, decimal places, unit shown in the note)]
CONVERSIONS = {
    5: [(r"mmol", Decimal("18.016"), 0, "mmol/L")],
    7: [(r"(?<!m)g\s*/\s*l\b", Decimal("0.1"), 1, "g/L")],
    9: [(r"10\s*\^?\s*[39³⁹]|10e[39]|thou|k\s*/\s*[uµ]l|x\s*10", Decimal(1000), 0, "×10³/µL")],
    10: [(r"lakh", Decimal(100000), 0, "lakh/µL"),
         (r"10\s*\^?\s*[39³⁹]|10e[39]|thou|k\s*/\s*[uµ]l|x\s*10", Decimal(1000), 0, "×10³/µL")],
    19: [(r"nmol", Decimal("0.4413"), 1, "nmol/L")],
    20: [(r"pmol", Decimal("1.355"), 0, "pmol/L")],
    22: [(r"nmol", Decimal("0.4"), 1, "nmol/L")],
    25: [(r"mmol", Decimal("4.008"), 1, "mmol/L")],
    26: [(r"mmol", Decimal("2.431"), 2, "mmol/L")],
    31: [(r"[uµ]mol", Decimal("5.585"), 0, "µmol/L")],
    32: [(r"mmol", Decimal("38.67"), 0, "mmol/L")],
    33: [(r"mmol", Decimal("38.67"), 0, "mmol/L")],
    34: [(r"mmol", Decimal("38.67"), 0, "mmol/L")],
    35: [(r"mmol", Decimal("88.57"), 0, "mmol/L")],
    36: [(r"[uµ]mol", 1 / Decimal("88.4"), 2, "µmol/L")],
    39: [(r"mg\s*/\s*mmol", Decimal("8.84"), 1, "mg/mmol")],
    40: [(r"[uµ]mol", 1 / Decimal("59.48"), 1, "µmol/L")],
    43: [(r"[uµ]mol", 1 / Decimal("17.1"), 2, "µmol/L")],
    44: [(r"(?<!m)g\s*/\s*l\b", Decimal("0.1"), 1, "g/L")],
    47: [(r"pmol", 1 / Decimal("12.87"), 2, "pmol/L")],
    48: [(r"mg\s*/\s*dl", Decimal(10), 1, "mg/dL")],
    6: [(r"mmol\s*/\s*mol", None, 1, "mmol/mol")],   # HbA1c: special formula below
}
CONVERSIONS = {k: [(re.compile(p), f, n, u) for p, f, n, u in v] for k, v in CONVERSIONS.items()}

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DATE_PATTERNS = [
    (re.compile(r"(?<!\d)(\d{4})[\-/.](\d{1,2})[\-/.](\d{1,2})(?!\d)"), "ymd"),
    (re.compile(r"(?<!\d)(\d{1,2})[\-/.](\d{1,2})[\-/.](\d{4})(?!\d)"), "dmy"),
    (re.compile(r"(?<!\d)(\d{1,2})[\s\-/.]*([a-z]{3})[a-z]*[\s\-/.,]*(\d{4})(?!\d)"), "dMy"),
    (re.compile(r"\b([a-z]{3})[a-z]*[\s.]+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})(?!\d)"), "Mdy"),
]
DATE_HINTS = (("collect", 3), ("sample", 3), ("drawn", 3), ("registered", 2), ("receiv", 2),
              ("report", 1), ("date", 1))
NOT_A_TEST_DATE = re.compile(r"birth|\bdob\b|d\.o\.b|valid|expir|print")


def _q(value, places):
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _dec(text):
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None


def _plain(d):
    """A Decimal as text without trailing zeros: 13.10 -> 13.1."""
    s = f"{d:f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def alt_units(test_id):
    """Other units a person may pick on the forms for this test (version 5.0), e.g. ['mmol/L']."""
    return [label for _, _, _, label in CONVERSIONS.get(test_id, [])]


ALL_ALT_UNITS = sorted({label for v in CONVERSIONS.values() for _, _, _, label in v})
BP_PAIR = re.compile(r"^\s*(\d{2,3})\s*/\s*(\d{2,3})\s*$")


def split_bp(text):
    """'120/80' -> ('120', '80'); anything else -> None."""
    m = BP_PAIR.match(text or "")
    return (m.group(1), m.group(2)) if m else None


def convert(test_id, value, unit):
    """(value in the app's unit, note or None). unit is the lower-case text after the number."""
    for pattern, factor, places, label in CONVERSIONS.get(test_id, []):
        if pattern.search(unit):
            if test_id == 6:      # IFCC mmol/mol to NGSP %
                new = _q(value / Decimal("10.929") + Decimal("2.15"), 1)
            else:
                new = _q(value * factor, places)
            return new, f"converted from {_plain(value)} {label}"
    # numbers that only make sense as thousands, when the unit was not printed
    if test_id == 9 and value < 300:
        return _q(value * 1000, 0), f"read {_plain(value)} as thousands per µL"
    if test_id == 10 and value < 2000:
        return _q(value * 1000, 0), f"read {_plain(value)} as thousands per µL"
    if test_id == 11 and value < 1:
        return _q(value * 100, 1), f"converted from {_plain(value)} L/L"
    return value, None


def read_line(line):
    """One result found on a line: (test_id, value, note) or None. Blood pressure gives two."""
    low = line.lower()
    if SKIP_LINE.search(low):
        return []
    bp = BP.search(low)
    if bp and re.search(r"blood\s+pressure|\bbp\b", low):
        return [(3, Decimal(bp.group(1)), None), (4, Decimal(bp.group(2)), None)]

    found = None
    m = UREA.search(low)
    if m and not re.search(r"ratio|urine", low):
        found = (38, m, "urea")
    else:
        for tid, rx in ALIASES:
            m = rx.search(low)
            if m and not (tid in EXCLUDE and EXCLUDE[tid].search(low)):
                found = (tid, m, None)
                break
    if not found:
        return []
    tid, m, kind = found
    rest = NAME_NUMBER.sub(" ", low[m.end():])
    n = NUMBER.search(rest)
    if not n:
        return []
    value = _dec(n.group(2))
    if value is None:
        return []
    unit = rest[n.end():n.end() + 24]
    notes = []
    if n.group(1):
        notes.append(f"reported as {n.group(1)}{_plain(value)}")
    if kind == "urea":
        # many Indian labs print urea; the app stores BUN (urea nitrogen)
        if re.search(r"mmol", unit):
            value, conv = _q(value * Decimal("2.8"), 1), f"BUN from urea {_plain(value)} mmol/L"
        else:
            value, conv = _q(value / Decimal("2.14"), 1), f"BUN from urea {_plain(value)} mg/dL"
    else:
        value, conv = convert(tid, value, unit)
    if conv:
        notes.append(conv)
    return [(tid, value, "; ".join(notes) or None)]


def find_report_date(lines, dob=None, today=None):
    """The sample collection date if the report shows one, else the most likely report date."""
    today = today or date.today()
    best = None
    for i, line in enumerate(lines):
        low = line.lower()
        if NOT_A_TEST_DATE.search(low):
            continue
        weight = max((w for word, w in DATE_HINTS if word in low), default=0)
        for rx, kind in DATE_PATTERNS:
            for m in rx.finditer(low):
                d = _to_date(m.groups(), kind)
                if d and d <= today and (dob is None or d > dob):
                    key = (weight, -i)
                    if best is None or key > best[0]:
                        best = (key, d)
    return best[1] if best else None


def _to_date(g, kind):
    try:
        if kind == "ymd":
            return date(int(g[0]), int(g[1]), int(g[2]))
        if kind == "dmy":                      # day first, as on Indian and most non-US reports
            return date(int(g[2]), int(g[1]), int(g[0]))
        if kind == "dMy":
            return date(int(g[2]), MONTHS[g[1][:3]], int(g[0])) if g[1][:3] in MONTHS else None
        if kind == "Mdy":
            return date(int(g[2]), MONTHS[g[0][:3]], int(g[1])) if g[0][:3] in MONTHS else None
    except (ValueError, KeyError):
        return None
    return None


def read_report(text, dob=None, today=None):
    """All results found in a report's text.

    Returns {"items": [{"test_id", "value", "note", "line"}], "date": date or None, "lines": n}.
    Only the first result of each test is kept (reports often repeat values in a summary).
    """
    text = (text or "")[:MAX_TEXT]
    lines = [" ".join(l.split()) for l in text.replace("\r", "\n").split("\n")]
    lines = [l for l in lines if l]
    items, seen = [], set()
    for line in lines:
        for tid, value, note in read_line(line):
            if tid in seen:
                continue
            seen.add(tid)
            items.append({"test_id": tid, "value": value, "note": note, "line": line[:160]})
    return {"items": items, "date": find_report_date(lines, dob, today), "lines": len(lines)}


def pdf_text(data):
    """Text of a PDF file (bytes). Returns (text, error message or None)."""
    if not data.startswith(b"%PDF"):
        return None, "That file is not a PDF."
    try:
        from pypdf import PdfReader
    except ImportError:
        return None, "Reading PDFs needs the pypdf package: run  pip install -r requirements.txt  and restart the app."
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                return None, "This PDF is password-protected. Open it, print it to a new PDF without a password, and upload that."
        parts = []
        for page in reader.pages[:MAX_PAGES]:
            try:
                parts.append(page.extract_text(extraction_mode="layout") or "")
            except TypeError:                   # older pypdf without layout mode
                parts.append(page.extract_text() or "")
    except Exception as e:   # pypdf raises many kinds of errors on damaged files; none must crash the page
        return None, f"The PDF could not be read ({type(e).__name__}). Try downloading it again from your lab."
    text = "\n".join(parts)
    if len(text.strip()) < 20:
        return None, ("This PDF has no text in it: it is probably a scan or a photo. The app cannot read scans yet. "
                      "Type the values instead, or copy the text from your lab's website and paste it below.")
    return text, None
