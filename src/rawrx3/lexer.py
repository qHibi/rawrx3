import re
from dataclasses import dataclass

from .errors import RawrError
from .uwufy import is_uwu, strip_stutter, uwufy_identifier, uwufy_text

KEYWORDS = {
    # uwufied Python keywords, plus fn / stwuct / dyn / impl
    "Fawse", "Twue", "NYone", "and", "as", "assewt", "bweak", "case", "continyue",
    "ewif", "ewse", "fow", "fn", "globaw", "if", "in", "is", "match", "nyot",
    "ow", "pass", "retuwn", "whiwe", "stwuct", "dyn", "impl",
    "impowt", "fwom",
    # word operators
    "plus", "minyus", "muwtiply", "divide", "moduwo",
}
RESERVED = {"async", "await", "class", "def", "except", "finyawwy", "lambda", "nyonlocaw",
            "raise", "twy", "with", "yiewd", "dew"}
HINTS = {"class": "stwuct + impl", "def": "fn"}
# spellings from before the current ruleset, kept only to point at the new one
RENAMED = {
    "wetuwn": "retuwn", "gwobaw": "globaw", "impw": "impl", "pwus": "plus",
    "muwtipwy": "muwtiply", "stw": "str", "Wist": "List", "Wesuwt": "Resuwt", "Eww": "Err",
    "wen": "len", "wange": "range", "wead_wine": "read_line", "wead_wine_waw": "read_line_raw",
    "gc_wive": "gc_live", "unwwap": "unwrap", "unwwap_ow": "unwrap_ow",
}

WORD_OPERATORS = {"+": "plus", "-": "minyus", "*": "muwtiply",
                  "/": "divide", "%": "moduwo"}
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"'}


@dataclass
class Token:
    kind: str    # int, float, str, ident, kw, op, eof
    value: object
    pos: tuple


TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comment>(//|\#)[^\n]*)
  | (?P<str>u?"(\\.|[^"\\\n])*")
  | (?P<float>\d[\d_]*\.\d[\d_]*([eE][+-]?\d+)?)
  | (?P<int>0x[0-9a-fA-F][0-9a-fA-F_]*|0b[01][01_]*|\d[\d_]*)
  | (?P<ident>(?:(?i:(?P<stutter>[a-z])-(?=(?P=stutter))))?[^\W\d]\w*)
  | (?P<end>:3(?!\d))
  | (?P<op>->|=>|==|!=|<=|>=|[{}()\[\],.:;<>=?])
""", re.VERBOSE)


def _string(raw, pos):
    plain = raw.startswith("u")
    body = raw[2:-1] if plain else raw[1:-1]
    out, run, i = [], [], 0

    def flush():  # uwufy whole words, never escape sequences
        text = "".join(run)
        out.append(text if plain else uwufy_text(text))
        run.clear()

    while i < len(body):
        c = body[i]
        if c == "\\":
            esc = body[i + 1]
            if esc not in ESCAPES:
                raise RawrError(f"unknown escape \\{esc}", pos)
            flush()
            out.append(ESCAPES[esc])
            i += 2
        else:
            run.append(c)
            i += 1
    flush()
    return "".join(out)


def lex(source):
    tokens, i, line, line_start = [], 0, 1, 0
    while i < len(source):
        pos = (line, i - line_start + 1)
        m = TOKEN_RE.match(source, i)
        if not m:
            c = source[i]
            if c in WORD_OPERATORS:
                raise RawrError(f"'{c}' is too scawy, use '{WORD_OPERATORS[c]}'", pos)
            if c == '"':
                raise RawrError("unterminated string", pos)
            raise RawrError(f"unexpected charactew {c!r}", pos)
        kind, text = m.lastgroup, m.group()
        if kind == "str":
            tokens.append(Token("str", _string(text, pos), pos))
        elif kind == "int":
            digits = text.replace("_", "")
            base = {"0x": 16, "0b": 2}.get(digits[:2], 10)
            tokens.append(Token("int", int(digits, base), pos))
        elif kind == "float":
            tokens.append(Token("float", float(text.replace("_", "")), pos))
        elif kind == "ident":
            name = strip_stutter(text)
            if name in RENAMED:
                raise RawrError(f"'{name}' is now spelled '{RENAMED[name]}'", pos)
            if not is_uwu(name):
                hint = HINTS.get(name, uwufy_identifier(name))
                raise RawrError(f"'{name}' is not uwu enough, use '{hint}' instead", pos)
            if name in RESERVED:
                extra = f", use '{HINTS[name]}'" if name in HINTS else ""
                raise RawrError(f"'{name}' is a resewved keywowd{extra}", pos)
            tokens.append(Token("kw" if name in KEYWORDS else "ident", name, pos))
        elif kind in ("end", "op"):
            tokens.append(Token("op", text, pos))
        newlines = text.count("\n")
        if newlines:
            line += newlines
            line_start = i + text.rfind("\n") + 1
        i = m.end()
    tokens.append(Token("eof", "<end of file>", (line, i - line_start + 1)))
    return tokens
