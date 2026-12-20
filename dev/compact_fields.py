"""One-off cleanup (8 Dec 2026): write simple form fields in the compact style claim.html already uses.

    <div class="field">                     <div class="field"><label for="x">Name</label>
      <label for="x">Name</label>     ->      <input id="x" ...></div>
      <input id="x" ...>
    </div>

Only fields whose label is one whole line and whose body has no <div> of its own are changed, so the
page looks the same. Prints how many lines each template lost.

    python dev/compact_fields.py            change the templates
    python dev/compact_fields.py --check    only count
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "HealthPortfolio", "templates")
OPEN = re.compile(r'^(\s*)<div class="field[^"]*"( [^>]*)?>\s*$')
LABEL = re.compile(r'^\s*<label\b.*</label>\s*$')


def compact(lines):
    eol = "
" if lines and lines[0].endswith("
") else "
"   # keep the file's own line endings
    out, i, saved = [], 0, 0
    while i < len(lines):
        m = OPEN.match(lines[i])
        if m and i + 2 < len(lines) and LABEL.match(lines[i + 1]):
            indent = m.group(1)
            j = i + 2
            while j < len(lines) and lines[j].rstrip() != indent + "</div>":
                if "<div" in lines[j] or "</div>" in lines[j] or not lines[j].startswith(indent + " "):
                    j = None
                    break
                j += 1
            if j is not None and j < len(lines) and j > i + 2:
                out.append(lines[i].rstrip() + lines[i + 1].strip() + "\n")
                body = lines[i + 2:j]
                out.extend(body[:-1])
                out.append(body[-1].rstrip("\n").rstrip() + "</div>\n")
                saved += 2
                i = j + 1
                continue
        out.append(lines[i])
        i += 1
    return out, saved


def main():
    check = "--check" in sys.argv
    total = 0
    for folder, _, files in os.walk(ROOT):
        for name in sorted(files):
            if not name.endswith(".html"):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8", newline="") as f:
                lines = f.readlines()
            new, saved = compact(lines)
            if saved:
                total += saved
                print(f"{os.path.relpath(path, ROOT):32} -{saved}")
                if not check:
                    with open(path, "w", encoding="utf-8", newline="") as f:
                        f.writelines(new)
    print("total lines saved:", total)


if __name__ == "__main__":
    main()
