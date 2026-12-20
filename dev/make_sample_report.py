"""Builds a sample lab report PDF (made-up values, an Indian-style layout) to try "Read a lab report PDF".

    python dev/make_sample_report.py              writes dev/sample_lab_report.pdf
    python dev/make_sample_report.py OUT.pdf      writes somewhere else

No libraries needed: the PDF is written by hand (one page, Courier, so the columns line up
the way a lab's PDF does). dev/e2e.py imports make_pdf() and SAMPLE_LINES from here.
"""
import os, sys
from datetime import date, timedelta

COLLECTED = date.today() - timedelta(days=4)
REPORTED = date.today() - timedelta(days=3)

SAMPLE_LINES = [
    "SAMPLE DIAGNOSTICS PVT. LTD.          (made-up report for testing)",
    "Patient : Sample Patient          Age/Sex : 41 Y / F",
    "Date of Birth : 12/04/1985        Ref. By : Self",
    f"Sample Collected : {COLLECTED:%d/%m/%Y} 08:10    Reported : {REPORTED:%d-%b-%Y}",
    "",
    "Test Name                        Result   Unit          Bio. Ref. Interval",
    "COMPLETE BLOOD COUNT",
    "Haemoglobin (Hb)                 11.4     g/dL          12.0 - 15.0   L",
    "Total Leucocyte Count (TLC)      6.9      10^3/µL       4.0 - 10.0",
    "Platelet Count                   2.6      lakhs/cumm    1.5 - 4.1",
    "PCV (Haematocrit)                35.2     %             36 - 46",
    "MCH                              26       pg            27 - 32",
    "DIABETES",
    "Glucose - Fasting                5.6      mmol/L        3.9 - 5.5",
    "HbA1c (Glycated Haemoglobin)     5.8      %             4.0 - 5.6",
    "Estimated Average Glucose        120      mg/dL",
    "LIPID PROFILE",
    "Cholesterol - Total              204      mg/dL         < 200",
    "HDL Cholesterol - Direct         52       mg/dL         > 50",
    "LDL Cholesterol                  128      mg/dL         < 100",
    "VLDL Cholesterol                 24       mg/dL         < 30",
    "Chol/HDL Ratio                   3.9",
    "Triglycerides                    120      mg/dL         < 150",
    "KIDNEY FUNCTION",
    "Urea                             24       mg/dL         17 - 43",
    "Creatinine                       62       µmol/L        45 - 90",
    "Uric Acid                        4.9      mg/dL         2.4 - 6.0",
    "LIVER FUNCTION",
    "SGPT (ALT)                       31       U/L           < 45",
    "SGOT (AST)                       28       U/L           < 43",
    "Bilirubin Total                  0.7      mg/dL         0.3 - 1.2",
    "Bilirubin Direct                 0.2      mg/dL         < 0.3",
    "Albumin/Globulin Ratio           1.5",
    "VITAMINS AND THYROID",
    "Vitamin D, 25-Hydroxy            38       nmol/L        75 - 250",
    "Vitamin B12                      240      pg/mL         211 - 911",
    "TSH 3rd Generation               2.8      µIU/mL        0.4 - 4.5",
    "hs-CRP                           < 0.5    mg/L          < 3.0",
    "Method : CLIA 1.2",
    "",
    "*** End of report ***",
]


def make_pdf(lines):
    """A one-page PDF with these lines of text (bytes)."""
    def esc(t):
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    body = ["BT", "/F1 8.5 Tf", "11 TL", "30 810 Td"] + [f"({esc(l)}) Tj T*" for l in lines] + ["ET"]
    content = "\n".join(body).encode("cp1252")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return out


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_lab_report.pdf")
    open(out, "wb").write(make_pdf(SAMPLE_LINES))
    print("wrote", out)
