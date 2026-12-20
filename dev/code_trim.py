"""Trims code for the printed source listing: keeps only the important notes.

Python: section headings (# ===== name) stay, every docstring becomes its first sentence on one line, and all
other comments go. SQL, CSS and JavaScript: section headings stay; the banners and every other remark go.
HTML templates: Jinja {# #} and <!-- --> comments go.
The Python result is checked to be the same program (only docstrings and comments differ).
"""
import ast
import io
import re
import tokenize

DIVIDER = re.compile(r"^\s*#\s*[=\-]{8,}\s*(.*)$")
SQL_SECTION = re.compile(r"^\s*--\s*-{8,}\s*(\S.*)$")
DOC_NODES = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def _docstring_expr(node):
    if isinstance(node, DOC_NODES) and node.body:
        first = node.body[0]
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
            return first
    return None


def _summary(text, limit=110):
    para = " ".join(text.strip().split("\n\n")[0].split())
    first = re.split(r"(?<=[.!?])\s", para, maxsplit=1)[0]
    if len(first) > limit:
        first = first[:limit].rsplit(" ", 1)[0] + " ..."
    first = first.replace("\\", "/").replace('"', "'")
    return first


def _shape(text):
    """The program with docstrings blanked: two versions with the same shape are the same program."""
    tree = ast.parse(text)
    for node in ast.walk(tree):
        expr = _docstring_expr(node)
        if expr:
            expr.value.value = ""
    return ast.dump(tree)


def trim_python(text):
    lines = text.split("\n")
    spans = []
    for node in ast.walk(ast.parse(text)):
        expr = _docstring_expr(node)
        if expr:
            spans.append((expr.lineno, expr.end_lineno, expr.col_offset, _summary(expr.value.value)))
    for start, end, col, summary in sorted(spans, reverse=True):
        lines[start - 1:end] = [" " * col + '"""' + summary + '"""']
    text2 = "\n".join(lines)
    lines2 = text2.split("\n")
    drop, cut = set(), {}
    for tok in tokenize.generate_tokens(io.StringIO(text2).readline):
        if tok.type != tokenize.COMMENT:
            continue
        row, col = tok.start
        line = lines2[row - 1]
        if DIVIDER.match(line):
            continue
        if line[:col].strip():
            cut[row] = col
        else:
            drop.add(row)
    out = [lines2[n - 1][:cut[n]].rstrip() if n in cut else lines2[n - 1]
           for n in range(1, len(lines2) + 1) if n not in drop]
    result = re.sub(r"\n{4,}", "\n\n\n", "\n".join(out)).strip("\n") + "\n"
    assert _shape(result) == _shape(text), "trimming changed the program"
    return result


def _sql_comment_at(line):
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif line.startswith("--", i):
            return i
    return -1


def trim_sql(text):
    out = []
    for line in text.split("\n"):
        at = _sql_comment_at(line)
        if at < 0:
            out.append(line)
        elif line[:at].strip():
            out.append(line[:at].rstrip())
        elif SQL_SECTION.match(line):
            out.append("-- " + SQL_SECTION.match(line).group(1))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip("\n") + "\n"


# ---------------------------------------------------------------- web files (HTML templates, CSS, JavaScript)
def trim_html(text):
    """Drop Jinja {# ... #} and HTML <!-- ... --> comments."""
    text = re.sub(r"[ \t]*\{#-?.*?-?#\}[ \t]*", "", text, flags=re.S)
    text = re.sub(r"[ \t]*<!--.*?-->[ \t]*", "", text, flags=re.S)
    lines = [ln.rstrip() for ln in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n") + "\n"


CSS_SECTION = re.compile(r"^/\*\s*-{8,}\s*(.*?)\s*\*/$")


def trim_css(text):
    """Keep the numbered section headings; drop the banner and every other comment."""
    def keep(m):
        return m.group(0) if CSS_SECTION.match(m.group(0)) else ""
    text = re.sub(r"/\*.*?\*/", keep, text, flags=re.S)
    lines = [ln.rstrip() for ln in text.split("\n")]
    out = [ln for i, ln in enumerate(lines) if ln.strip() or (i and lines[i - 1].strip())]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip("\n") + "\n"


JS_SECTION = re.compile(r"^(\s*)//\s*-{8,}\s*(.*)$")


def _js_code_and_comment(line, in_block):
    """Split one line into code and whether it had a comment; strings are respected."""
    out, i, quote = [], 0, None
    while i < len(line):
        ch = line[i]
        if in_block:
            end = line.find("*/", i)
            if end < 0:
                return "".join(out), True
            i, in_block = end + 2, False
            continue
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < len(line):
                out.append(line[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "'\"`":
            quote = ch
        elif line.startswith("//", i):
            break
        elif line.startswith("/*", i):
            in_block = True
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out), in_block


def trim_js(text):
    """Keep the section headings (// ------ name); drop every other comment."""
    out, in_block = [], False
    lines = text.split("\n")
    for n, line in enumerate(lines):
        m = JS_SECTION.match(line)
        if m and not in_block:
            title = m.group(2)
            nxt = lines[n + 1].strip() if n + 1 < len(lines) else ""
            if nxt.startswith("//") and ":" in title:
                title = title.split(":")[0]
            out.append(f"{m.group(1)}// ---------------- {title}")
            continue
        was_comment = "//" in line or "/*" in line or in_block
        code, in_block = _js_code_and_comment(line, in_block)
        code = code.rstrip()
        if code.strip() or not was_comment:
            out.append(code)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip("\n") + "\n"


def trim(path, text):
    if path.endswith(".py"):
        return trim_python(text)
    if path.endswith(".sql"):
        return trim_sql(text)
    if path.endswith(".html"):
        return trim_html(text)
    if path.endswith(".css"):
        return trim_css(text)
    if path.endswith(".js"):
        return trim_js(text)
    raise ValueError(path)
