"""UI audit (design 6.0): classes used in templates/JS/Python but missing from style.css, and the reverse;
icon names used but missing from icons.svg."""
import io, os, re, glob
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "HealthPortfolio")
css = io.open(os.path.join(APP, "static/css/style.css"), encoding="utf-8").read()
css_nocomment = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
defined = set(re.findall(r"\.(-?[_a-zA-Z][\w-]*)", re.sub(r"url\([^)]*\)", "", css_nocomment)))

used = {}
files = glob.glob(os.path.join(APP, "templates", "**", "*.html"), recursive=True)
files += glob.glob(os.path.join(APP, "static", "js", "*.js")) + glob.glob(os.path.join(APP, "*.py"))
for f in files:
    s = io.open(f, encoding="utf-8").read()
    for m in re.finditer(r'class="([^"]*)"', s):
        raw = m.group(1)
        raw = re.sub(r"\{\{.*?\}\}|\{%.*?%\}", " ", raw)   # drop jinja parts
        for c in raw.split():
            if re.fullmatch(r"[a-zA-Z][\w-]*", c):
                used.setdefault(c, set()).add(os.path.relpath(f, APP))
    # classList / className in JS
    for m in re.finditer(r"classList\.(?:add|remove|toggle|contains)\(\s*['\"]([\w-]+)['\"]", s):
        used.setdefault(m.group(1), set()).add(os.path.relpath(f, APP))
    # jinja literal strings that look like classes inside class attr expressions: ' some-off'
    for m in re.finditer(r'class="[^"]*\{\{([^}]*)\}\}', s):
        for lit in re.findall(r"['\"]\s*([\w -]+?)\s*['\"]", m.group(1)):
            for c in lit.split():
                if re.fullmatch(r"[a-z][\w-]*", c):
                    used.setdefault(c, set()).add(os.path.relpath(f, APP) + " (expr)")

missing = sorted(c for c in used if c not in defined)
print("USED BUT NOT IN CSS:", len(missing))
for c in missing:
    print(f"  {c:28} {', '.join(sorted(used[c]))[:110]}")
unused = sorted(c for c in defined if c not in used and not re.fullmatch(r"w\d+", c))
print("\nIN CSS BUT NOT FOUND IN MARKUP (may be built dynamically):", len(unused))
print("  " + " ".join(unused))

svg = io.open(os.path.join(APP, "static/icons.svg"), encoding="utf-8").read()
have = set(re.findall(r'<symbol[^>]*id="([\w-]+)"', svg))
icons_used = {}
for f in files:
    s = io.open(f, encoding="utf-8").read()
    for m in re.finditer(r"icon\(\s*['\"]([\w-]+)['\"]", s):
        icons_used.setdefault(m.group(1), set()).add(os.path.relpath(f, APP))
    for m in re.finditer(r"(?:side|tab|row)\([^)]*?,\s*[^,]*?,\s*['\"]([\w-]+)['\"]", s):
        icons_used.setdefault(m.group(1), set()).add(os.path.relpath(f, APP) + " (macro)")
print("\nICONS USED BUT MISSING:", sorted(i for i in icons_used if i not in have))
print("ICONS DEFINED BUT UNUSED:", sorted(i for i in have if i not in icons_used))
