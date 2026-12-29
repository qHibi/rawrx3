import re
from dataclasses import dataclass

from . import swears
from .errors import RawrError
from .sounds import SOUND_PATTERN, sound_at
from .uwufy import is_uwu, strip_stutter, uwufy_identifier, uwufy_text
from .words import KEYWORDS, placeholder_end, stutter_string_at

RESERVED = {"async", "await", "class", "def", "except", "finawwy", "lambda", "nonlocaw",
            "raise", "try", "with", "yiewd", "dew"}
HINTS = {"class": "stwuct + impl", "def": "fn"}
# spellings from before the current ruleset, kept only to point at the new one
RENAMED = {
    "wetuwn": "retuwn", "weturn": "retuwn", "gwobaw": "globaw", "impw": "impl", "pwus": "plus",
    "muwtipwy": "muwtiply", "stw": "str", "Wist": "List", "Wesuwt": "Result", "Resuwt": "Result", "fow": "for", "ow": "or",
    "Nyone": "NYone", "unwwap_ow": "unwrap_or", "Eww": "Err",
    "wen": "len", "wange": "range", "wead_wine": "read_line", "wead_wine_waw": "read_line_raw",
    "gc_wive": "gc_live", "unwwap": "unwrap", "unwrap_ow": "unwrap_or",
}

WORD_OPERATORS = {"+": "plus", "-": "minyus", "*": "muwtiply",
                  "/": "divide", "%": "moduwo",
                  "^": "bitxow", "&": "bitand"}
ESCAPES = {"e": "\x1b", "'": "'", "~": "~", "{": "{", "}": "}", "n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"'}


# what the plain spellings mean once you told the compiler to fuck off
PLAIN = {p: uwufy_identifier(p) for p in (
    "False True None assert break continue for global not return while struct import from "
    "minus multiply modulo print include private please enum".split())}
PLAIN["print"] = "pwint"


@dataclass
class Token:
    kind: str    # int, float, str, ident, kw, op, eof
    value: object
    pos: tuple


TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comment>(//|\#)[^\n]*)
  | (?P<dumb>-[ \t][^~\n:]*~)
  | (?P<str>"(\\.|[^"\\\n])*"|'(\\.|[^'\\\n])*')
  | (?P<float>\d[\d_]*\.\d[\d_]*([eE][+-]?\d+)?)
  | (?P<int>0x[0-9a-fA-F][0-9a-fA-F_]*|0b[01][01_]*|\d[\d_]*)
  | (?P<purrs>\*purrs\*)
  | (?P<sound>""" + SOUND_PATTERN + r""")
  | (?P<ident>(?:(?i:(?P<stutter>[a-z])-(?=(?P=stutter))))?[^\W\d]\w*)
  | (?P<end>:3(?!\d))
  | (?P<op>->|=>|\+\+|--|\.\.|\||\?\?|==|!=|<=|>=|[{}()\[\],.:;<>=?~])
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


def _quoted(raw, pos, level, options):
    """A quoted string: uwufied text. Text that starts with a letter needs a {placeholder}.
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
            tokens = lex(code, level, sounds=False, origin=(line, column + i + 2), **options)
            parts += ["".join(run), tokens]
            run, i = [], end + 1
        elif c == "}":
            raise RawrError("a } on its own? write }} if you weally want one", pos)
        else:
            run.append(c)
            i += 1
    parts.append("".join(run))
    if len(parts) == 1 and parts[0][:1].isalpha() and not (options["rude"] or options["trusted"]):
        text = parts[0]
        fix = stutter_form(text)
        raise RawrError(f"quotes awe fow {{interpolation}} and you gave me nyothing to put in! "
                        f"If you just want plain text, stutter it: {fix}", pos, soft=True,
                        fix=(column, column + len(raw), fix))
    # with nothing to interpolate, quotes stand in for a stutter string: exact text
    if len(parts) == 1 or options["trusted"]:
        return parts
    seen = [0, False]
    return [uwufy_text(p, level, seen, p is parts[-1]) if isinstance(p, str) else p for p in parts]


def lex(source, level=2, sounds=True, origin=(1, 1), rude=False, trusted=False, problems=None):
    """Tokens of `source`. With a `problems` list, mistakes are collected there
    and lexing goes on; without one the first mistake is raised.

    `rude` is what you get after telling the compiler to fuck off: no uwu names,
    sounds or cuwse checks, and `;` ends statements. `trusted` is for the
    standard library."""
    tokens, i, line, line_start = [], 0, origin[0], 1 - origin[1]
    names, owed = 0, None  # owed: (sound, number, name, position)
    brackets, reported = [], set()
    loose = rude or trusted
    sounds = sounds and not loose

    def report(error):
        if problems is None:
            raise error
        error.soft = True
        problems.append(error)

    def missing():
        nonlocal owed
        sound, number, name, where = owed
        owed = None
        end = where[1] + len(name)
        report(RawrError(f"name #{number} '{name}' needs '{sound}' after it "
                         "('rawrx3 fix' adds the sounds, if you beg)", where, fix=(end, end, f" {sound}")))

    def add(kind, value):
        tokens.append(Token(kind, value, pos))

    def previous():
        if not tokens:
            return None
        last = tokens[-1]
        return last.value if last.kind == "op" or last.value in ("pwease", "pwivate") else False

    def directive():
        last = [t.value for t in tokens[-2:]]
        return last[-1:] == ["pwease"] or (len(last) == 2 and last[0] == "pwease"
                                           and last[1] in ("incwude", "include"))

    while i < len(source):
        pos = (line, i - line_start + 1)
        string = stutter_string_at(source, i, previous())
        if string:
            if owed:
                missing()
            value = _stutter_value(string.group(), pos)
            if not loose and not string["lead"].isalpha():
                quoted = '"' + string.group()[2:-1] + '"'
                report(RawrError(f"that stuttew looks so dumb. It doesn't stawt with a lettew, "
                                 f"just wwite {quoted}", pos,
                                 fix=(pos[1], pos[1] + len(string.group()), quoted)))
            add("str", value)
            i = string.end()
            continue
        m = TOKEN_RE.match(source, i)
        if not m:
            c = source[i]
            if c in WORD_OPERATORS:
                report(RawrError(f"'{c}' is too scawy, use '{WORD_OPERATORS[c]}'", pos,
                                 fix=(pos[1], pos[1] + 1,
                                      (" " if i and source[i - 1].isalnum() else "") + WORD_OPERATORS[c]
                                      + ("" if source[i + 1:i + 2] in (" ", "=") else " "))))
                add("kw", WORD_OPERATORS[c])
                i += 1
                continue
            unterminated = c in "\"'"
            report(RawrError("unterminated string" if unterminated else f"unexpected chawacter {c!r}", pos))
            end = source.find("\n", i)
            i = (len(source) if end < 0 else end) if unterminated else i + 1
            continue
        kind, text = m.lastgroup, m.group()
        if text == "u" and source[i + 1:i + 2] in ('"', "'"):
            report(RawrError("u-strings awe gone, stutter it instead: h-hello~", pos))
            i += 1
            continue
        if kind == "sound":
            if loose:
                pass
            elif owed and text == owed[0]:
                owed = None
            elif owed:
                missing()
            else:
                report(RawrError(f"'{text}' is nyot due here ('rawrx3 fix' places the sounds)", pos,
                                 fix=(pos[1], pos[1] + len(text), "")))
        elif owed and kind not in ("ws", "comment"):
            missing()
        if kind == "comment" and not loose:
            curse = swears.find(text)
            if curse:
                start = pos[1] + curse.start()
                report(RawrError(f"a CUWSE WOWD in youw comment?! '{curse.group()}' is nyot awwowed",
                                 (line, start), fix=(start, pos[1] + curse.end(), "nyaa")))
        elif kind == "dumb":
            report(RawrError(f"'{text}' looks so dumb, what even is that", pos))
            add("str", text[2:-1])
        elif kind == "str":
            if directive():
                add("str", text[1:-1])
            else:
                try:
                    options = {"rude": rude, "trusted": trusted}
                    add("interp", _quoted(text, pos, level, options))
                except RawrError as e:
                    report(e)
                    add("str", text[1:-1])
        elif kind == "int":
            digits = text.replace("_", "")
            base = {"0x": 16, "0b": 2}.get(digits[:2], 10)
            add("int", int(digits, base))
        elif kind == "float":
            add("float", float(text.replace("_", "")))
        elif kind == "ident":
            name = strip_stutter(text)
            if name == "import":
                name = "impowt"
            elif name == "from":
                name = "fwom"
            if rude:
                name = PLAIN.get(name, name)
            elif not trusted:
                if name in RENAMED:
                    if name not in reported:
                        reported.add(name)
                        report(RawrError(f"'{name}' is now spelled '{RENAMED[name]}'", pos,
                                         fix=(pos[1], pos[1] + len(text), RENAMED[name])))
                    name = RENAMED[name]
                elif name != "impowt" and not is_uwu(name) and name not in reported:
                    reported.add(name)
                    hint = HINTS.get(name, uwufy_identifier(name))
                    complaint = RawrError(f"'{name}' is not uwu enough, use '{hint}' instead", pos,
                                          fix=(pos[1], pos[1] + len(text), hint))
                    complaint.name = name  # forgiven later if it is a C++ function
                    report(complaint)
            if name in RESERVED:
                extra = f", use '{HINTS[name]}'" if name in HINTS else ""
                report(RawrError(f"'{name}' is a resewved keywowd{extra}", pos))
            # fwom is only speciaw whewe an impowt stawts, so a fiewd can be cawwed it
            add("kw" if name in KEYWORDS and name != "fwom" else "ident", name)
            names += 1
            if sounds and sound_at(names):
                owed = (sound_at(names), names, text, pos)
        elif text == "~":
            if not loose:
                report(RawrError('a lonely ~ looks dumb, wwite "" fow an empty stwing', pos,
                                 fix=(pos[1], pos[1] + 1, '""')))
            add("str", "")
        elif kind in ("end", "op", "purrs"):
            if text in "([{" and len(text) == 1:
                brackets.append(text)
            elif text in ")]}" and len(text) == 1 and brackets:
                brackets.pop()
            if rude and text == ";" and brackets[-1:] != ["["]:
                text = ":3"
            elif rude and text == ":3":
                report(RawrError("you told me to fuck off, so it's ';' now", pos))
            add("op", text)
        newlines = text.count("\n")
        if newlines:
            line += newlines
            line_start = i + text.rfind("\n") + 1
        i = m.end()
    if owed:
        missing()
    tokens.append(Token("eof", "<end of file>", (line, i - line_start + 1)))
    return tokens
