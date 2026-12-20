"""Removes the doctor report's own styles from style.css (8 Dec 2026, after remove_doctor_report.py).

    python dev/remove_doctor_report_css.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import io

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "HealthPortfolio")


def patch(rel, pairs, root=APP):
    path = os.path.join(root, rel)
    s = io.open(path, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:80])
        s = s.replace(a, b)
    io.open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)

def css():
    """Second pass (same day): the report's own styles, unused once the page is gone."""
    lines = [
        ".report { background: var(--surface); border: 1px solid var(--sep); border-radius: var(--radius); padding: 30px; }\n",
        ".report-head { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; border-bottom: 2px solid var(--text); padding-bottom: 12px; margin-bottom: 16px; }\n",
        ".report-head p { margin: 0; }\n",
        ".report section { margin-bottom: 18px; }\n",
        ".report-flags { margin: 0; padding-left: 20px; }\n",
        ".report tr.flag td { font-weight: 600; }\n",
        ".report-foot { font-size: .8rem; color: var(--muted); border-top: 1px solid var(--sep); padding-top: 10px; }\n",
    ]
    patch(os.path.join("static", "css", "style.css"), [(l, "") for l in lines] + [
        ("18. reading pages, report, privacy", "18. reading pages, privacy"),
        ("  .panel, .report { border: 0; padding: 0; box-shadow: none; }", "  .panel { border: 0; padding: 0; box-shadow: none; }"),
    ])



if __name__ == "__main__":
    css()
