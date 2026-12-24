import re
from dataclasses import dataclass

from .errors import RawrError

KEYWORDS = {
    # uwufied Python keywords, plus fn / stwuct / dyn / impw
    "Fawse", "Twue", "None", "and", "as", "assewt", "bweak", "case", "continue",
    "ewif", "ewse", "fow", "fn", "gwobaw", "if", "in", "is", "match", "not",
    "ow", "pass", "wetuwn", "whiwe", "stwuct", "dyn", "impw",
    "impowt", "fwom",
    # word operators
    "pwus", "minus", "muwtipwy", "divide", "moduwo",
}
RESERVED = {"async", "await", "dew", "except", "finawwy",
            "wambda", "nonwocaw", "waise", "twy", "with", "yiewd", "def"}

WORD_OPERATORS = {"+": "pwus", "-": "minus", "*": "muwtipwy",
                  "/": "divide", "%": "moduwo"}
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"'}


def uwufy(text):
    return text.translate(str.maketrans("rlRL", "wwWW"))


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
  | (?P<ident>[^\W\d]\w*)
  | (?P<end>:3(?!\d))
  | (?P<op>->|=>|==|!=|<=|>=|[{}()\[\],.:;<>=?])
""", re.VERBOSE)


def _string(raw, pos):
    plain = raw.startswith("u")
    body = raw[2:-1] if plain else raw[1:-1]
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == "\\":
            esc = body[i + 1]
            if esc not in ESCAPES:
                raise RawrError(f"unknown escape \\{esc}", pos)
            out.append(ESCAPES[esc])
            i += 2
        else:
            # uwufy only literal characters, never escape sequences
            out.append(c if plain else uwufy(c))
            i += 1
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
            raise RawrError(f"unexpected chawacter {c!r}", pos)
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
            if uwufy(text) != text:
                hint = {"class": "stwuct + impw", "def": "fn"}.get(text, uwufy(text))
                raise RawrError(f"'{text}' is not uwu enough, use '{hint}' instead", pos)
            if text in RESERVED:
                extra = ", use 'fn'" if text == "def" else ""
                raise RawrError(f"'{text}' is a wesewved keywowd{extra}", pos)
            tokens.append(Token("kw" if text in KEYWORDS else "ident", text, pos))
        elif kind in ("end", "op"):
            tokens.append(Token("op", text, pos))
        newlines = text.count("\n")
        if newlines:
            line += newlines
            line_start = i + text.rfind("\n") + 1
        i = m.end()
    tokens.append(Token("eof", "<end of file>", (line, i - line_start + 1)))
    return tokens
