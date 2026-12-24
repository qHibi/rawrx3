import re
from dataclasses import dataclass

from .errors import RawrError
from .sounds import SOUND_PATTERN, sound_at
from .uwufy import is_uwu, strip_stutter, uwufy_identifier, uwufy_text
from .words import KEYWORDS, placeholder_end, stutter_string_at

RESERVED = {"async", "await", "class", "def", "except", "finawwy", "lambda", "nonlocaw",
            "raise", "try", "with", "yiewd", "dew"}
HINTS = {"class": "stwuct + impl", "def": "fn"}
# spellings from before the current ruleset, kept only to point at the new one
RENAMED = {
    "wetuwn": "retuwn", "gwobaw": "globaw", "impw": "impl", "pwus": "plus",
    "muwtipwy": "muwtiply", "stw": "str", "Wist": "List", "Wesuwt": "Result", "Resuwt": "Result", "fow": "for", "ow": "or",
    "Nyone": "NYone", "unwwap_ow": "unwrap_or", "Eww": "Err",
    "wen": "len", "wange": "range", "wead_wine": "read_line", "wead_wine_waw": "read_line_raw",
    "gc_wive": "gc_live", "unwwap": "unwrap", "unwrap_ow": "unwrap_or",
}

WORD_OPERATORS = {"+": "plus", "-": "minyus", "*": "muwtiply",
                  "/": "divide", "%": "moduwo"}
ESCAPES = {"'": "'", "~": "~", "{": "{", "}": "}", "n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"'}


@dataclass
class Token:
    kind: str    # int, float, str, ident, kw, op, eof
    value: object
    pos: tuple


TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comment>(//|\#)[^\n]*)
  | (?P<str>"(\\.|[^"\\\n])*"|'(\\.|[^'\\\n])*')
  | (?P<float>\d[\d_]*\.\d[\d_]*([eE][+-]?\d+)?)
  | (?P<int>0x[0-9a-fA-F][0-9a-fA-F_]*|0b[01][01_]*|\d[\d_]*)
  | (?P<purrs>\*purrs\*)
  | (?P<sound>""" + SOUND_PATTERN + r""")
  | (?P<ident>(?:(?i:(?P<stutter>[a-z])-(?=(?P=stutter))))?[^\W\d]\w*)
  | (?P<end>:3(?!\d))
  | (?P<op>->|=>|==|!=|<=|>=|[{}()\[\],.:;<>=?~])
""", re.VERBOSE)


def _escape(body, i, pos):
    if body[i + 1] not in ESCAPES:
        raise RawrError(f"unknown escape \\{body[i + 1]}", pos)
    return ESCAPES[body[i + 1]]


def stutter_form(text):
    """How to write `text` as a stutter string, or None if it cannot be one."""
    if not text:
        return "~"
    if text[0] in " \t\n\"'~\\{}()[]":
        return None
    shown = text.replace("\\", "\\\\").replace("~", "\\~").replace("\n", "\\n").replace("\t", "\\t")
    return f"{text[0]}-{shown}~"


def _stutter_value(raw, pos):
    """The text of `h-hello~`: escapes apply, nothing is uwufied."""
    body, out, i = raw[2:-1], [], 0
    while i < len(body):
        if body[i] == "\\":
            out.append(_escape(body, i, pos))
            i += 2
        else:
            out.append(body[i])
            i += 1
    return "".join(out)


def _quoted(raw, pos, level):
    """A quoted string: uwufied text with at least one {placeholder}.
    Returns a list of str and token lists."""
    body, parts, run, i = raw[1:-1], [], [], 0
    line, column = pos
    while i < len(body):
        c = body[i]
        if c == "\\":
            run.append(_escape(body, i, pos))
            i += 2
        elif body.startswith(("{{", "}}"), i):
            run.append(c)
            i += 2
        elif c == "{":
            end = placeholder_end(body, i)
            if end < 0:
                raise RawrError("you opened a { and nyever closed it", pos)
            code = body[i + 1:end]
            if not code.strip():
                raise RawrError("an empty {} holds nyothing, put something in it", pos)
            tokens = lex(code, level, sounds=False, origin=(line, column + i + 2))
            parts += ["".join(run), tokens]
            run, i = [], end + 1
        elif c == "}":
            raise RawrError("a } on its own? write }} if you weally want one", pos)
        else:
            run.append(c)
            i += 1
    parts.append("".join(run))
    if len(parts) == 1:
        text = parts[0]
        fix = stutter_form(text)
        hint = f"stutter it: {fix}" if fix else "join a stutter string to it with 'plus'"
        raise RawrError(f"quotes awe fow {{interpolation}} and you gave me nyothing to put in! "
                        f"If you just want plain text, {hint}", pos)
    seen = [0, False]
    return [uwufy_text(p, level, seen, p is parts[-1]) if isinstance(p, str) else p for p in parts]


def lex(source, level=2, sounds=True, origin=(1, 1)):
    tokens, i, line, line_start = [], 0, origin[0], 1 - origin[1]
    names, owed = 0, None  # owed: (sound, number, name, position)

    def missing():
        sound, number, name, where = owed
        return RawrError(f"name #{number} '{name}' needs '{sound}' after it "
                         "('rawrx3 nya' adds the sounds fow you)", where)
    while i < len(source):
        pos = (line, i - line_start + 1)
        string = stutter_string_at(source, i, tokens[-1].value if tokens and tokens[-1].kind == "op" else (
            None if not tokens else False))
        if string:
            if owed:
                raise missing()
            tokens.append(Token("str", _stutter_value(string.group(), pos), pos))
            i = string.end()
            continue
        m = TOKEN_RE.match(source, i)
        if not m:
            c = source[i]
            if c in WORD_OPERATORS:
                raise RawrError(f"'{c}' is too scawy, use '{WORD_OPERATORS[c]}'", pos)
            if c in "\"'":
                raise RawrError("unterminated string", pos)
            raise RawrError(f"unexpected chawacter {c!r}", pos)
        kind, text = m.lastgroup, m.group()
        if text == 'u' and source[i + 1:i + 2] in ('"', "'"):
            raise RawrError("u-strings awe gone, stutter it instead: h-hello~", pos)
        if kind == "sound":
            if not owed:
                raise RawrError(f"'{text}' is nyot due here ('rawrx3 nya' places the sounds)", pos)
            if text != owed[0]:
                raise missing()
            owed = None
        elif owed and kind not in ("ws", "comment"):
            raise missing()
        if kind == "str":
            tokens.append(Token("interp", _quoted(text, pos, level), pos))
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
            names += 1
            if sounds and sound_at(names):
                owed = (sound_at(names), names, text, pos)
        elif text == "~":
            tokens.append(Token("str", "", pos))
        elif kind in ("end", "op", "purrs"):
            tokens.append(Token("op", text, pos))
        newlines = text.count("\n")
        if newlines:
            line += newlines
            line_start = i + text.rfind("\n") + 1
        i = m.end()
    if owed:
        raise missing()
    tokens.append(Token("eof", "<end of file>", (line, i - line_start + 1)))
    return tokens
