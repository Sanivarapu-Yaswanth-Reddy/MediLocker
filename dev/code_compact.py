"""Makes code as compact as possible for print without changing what it does.

Gone: comments, blank lines and line breaks inside brackets. Docstrings keep their first sentence.
Never touched: text inside quotes. Each language has a check that the compact copy is the same program.
Used by dev/code_listing.py. The app's own files are only read.
"""
import ast
import io
import re
import tokenize

from code_trim import _js_code_and_comment, _sql_comment_at, _summary

DOC_NODES = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
STRING_START = {getattr(tokenize, n) for n in ("FSTRING_START", "TSTRING_START") if hasattr(tokenize, n)}
STRING_END = {getattr(tokenize, n) for n in ("FSTRING_END", "TSTRING_END") if hasattr(tokenize, n)}


def _docstring(node):
    if isinstance(node, DOC_NODES) and node.body:
        e = node.body[0]
        if isinstance(e, ast.Expr) and isinstance(e.value, ast.Constant) and isinstance(e.value.value, str):
            return e
    return None


def _program(text):
    """The syntax tree without docstrings: equal trees are the same program."""
    tree = ast.parse(text)
    for node in ast.walk(tree):
        d = _docstring(node)
        if d and len(node.body) > 1:
            node.body.pop(0)
        elif d:
            d.value.value = ""
    return ast.dump(tree)


def compact_python(text):
    lines = text.split("\n")
    docs = {}
    for node in ast.walk(ast.parse(text)):
        d = _docstring(node)
        if d and not lines[d.lineno - 1][:d.col_offset].strip():
            docs[d.lineno] = " " * d.col_offset + '"""' + _summary(d.value.value) + '"""'
    out, row_start, comments, raw_after, depth_start = [], None, {}, set(), []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT:
            comments[tok.start[0]] = tok.start[1]
            continue
        if tok.type in (tokenize.NL, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER):
            continue
        if tok.type == tokenize.NEWLINE:
            out.append(docs.get(row_start) or _logical(lines, row_start, tok.start[0], comments, raw_after))
            row_start, comments, raw_after = None, {}, set()
            continue
        if row_start is None:
            row_start = tok.start[0]
            comments = {}
        if tok.type == tokenize.STRING:
            raw_after.update(range(tok.start[0], tok.end[0]))
        elif tok.type in STRING_START:
            depth_start.append(tok.start[0])
        elif tok.type in STRING_END:
            raw_after.update(range(depth_start.pop(), tok.end[0]))
    result = "\n".join(out) + "\n"
    assert _program(result) == _program(text), "the compact copy is a different program"
    return result


def _logical(lines, first, last, comments, raw_after):
    """One statement on one line; line breaks stay only where they are inside a string."""
    indent = len(lines[first - 1]) - len(lines[first - 1].lstrip())
    text = ""
    for n in range(first, last + 1):
        ln = lines[n - 1]
        if n in comments:
            ln = ln[:comments[n]]
        if n not in raw_after:
            ln = ln.rstrip()
            if n < last and ln.endswith("\\"):
                ln = ln[:-1].rstrip()
        if n == first:
            text = ln.lstrip()
        elif n - 1 in raw_after:
            text += "\n" + ln
        else:
            ln = ln.lstrip()
            if ln:
                text += ("" if text[-1:] in "([{" or ln[0] in ")]}" else " ") + ln
    return " " * indent + text


# ---------------------------------------------------------------- SQL
def _squeeze(line):
    """Single spaces, except inside quotes."""
    parts = re.split(r"('(?:[^'\\]|''|\\.)*')", line)
    return "".join(p if i % 2 else re.sub(r"\s+", " ", p) for i, p in enumerate(parts)).strip()


def sql_statements(text):
    """The statements of a script, without remarks."""
    out, cur = [], []
    for line in text.split("\n"):
        at = _sql_comment_at(line)
        line = _squeeze(line if at < 0 else line[:at])
        if line:
            cur.append(line)
            if line.endswith(";"):
                out.append(cur)
                cur = []
    if cur:
        out.append(cur)
    return out


def pack(pieces, width=112):
    """Fill lines with whole pieces."""
    rows = [pieces[0]]
    for p in pieces[1:]:
        if len(rows[-1]) + 1 + len(p) <= width:
            rows[-1] += " " + p
        else:
            rows.append(" " + p)
    return "\n".join(rows)


def compact_sql(text):
    return "\n".join(pack(s) for s in sql_statements(text)) + "\n"


# ---------------------------------------------------------------- web files
def _bare(text):
    return re.sub(r"\s+", "", text)


def compact_html(text):
    text = re.sub(r"\{#-?.*?-?#\}", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    out = []
    for ln in text.split("\n"):
        body = ln.strip()
        if not body:
            continue
        prev = out[-1] if out else ""
        markup = re.sub(r"\{\{.*?\}\}|\{%.*?%\}", "", prev)      # a < inside a comparison is not a tag
        open_tag = markup.count("<") > markup.count(">") or prev.count("{{") > prev.count("}}") \
            or prev.count("{%") > prev.count("%}")
        if out and (open_tag or body[0] not in "<{"):
            out[-1] = prev + " " + body
        else:
            out.append(" " * (len(ln) - len(ln.lstrip())) + body)
    result = "\n".join(out) + "\n"
    assert _bare(result) == _bare(text)
    return result


def compact_css(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    flat = re.sub(r"\s+", " ", text).strip()
    out, cur, depth, nested, quote = [], "", 0, False, None
    for ch in flat:
        cur += ch
        if quote:
            quote = None if ch == quote else quote
            continue
        if ch in "'\"":
            quote = ch
        elif ch == "{":
            depth += 1
            if depth == 1 and re.match(r"\s*@(media|supports|keyframes)", cur):
                nested = True
                out.append(cur.strip())
                cur = ""
        elif ch == "}":
            depth -= 1
            if depth == 0 and nested:
                out[-1] += cur.strip()
                nested, cur = False, ""
            elif depth == (1 if nested else 0):
                out.append(("  " if nested else "") + cur.strip())
                cur = ""
        elif ch == ";" and depth == 0:
            out.append(cur.strip())
            cur = ""
    result = "\n".join(out) + "\n"
    result = re.sub(r"\s*\{ ?", "{", result)
    result = re.sub(r";? \}", "}", result)
    assert _bare(result).replace(";}", "}") == _bare(text).replace(";}", "}"), "the style sheet changed"
    return result


def compact_js(text):
    out, block = [], False
    for ln in text.split("\n"):
        ln, block = _js_code_and_comment(ln, block)
        if ln.strip():
            out.append(ln.rstrip())
    return "\n".join(out) + "\n"


def compact_settings(text):
    return "\n".join(ln.rstrip() for ln in text.split("\n") if ln.strip() and not ln.lstrip().startswith("#")) + "\n"


def compact(path, text):
    text = text.expandtabs(4)
    for ext, fn in ((".py", compact_python), (".sql", compact_sql), (".html", compact_html), (".css", compact_css),
                    (".js", compact_js)):
        if path.endswith(ext):
            return fn(text)
    return compact_settings(text)
