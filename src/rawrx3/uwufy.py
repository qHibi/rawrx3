"""The kawaii uwu sugoi ruleset, v2 (see docs/uwufy.md). Deterministic, no randomness.

`runtime.hpp` has a C++ port of `uwufy_text` for the `uwu()` built-in; the
tests check that both agree.
"""
import re

from .sounds import SOUND_PATTERN, sound_at
from .words import (BUILTINS, KEYWORDS, STATEMENT_START, placeholder_end,
                    stutter_string_at)

DICTIONARY = {
    "you": "chu", "your": "chur", "the": "da", "this": "dis", "that": "dat",
    "what": "wut", "love": "wuv", "please": "pwease", "small": "smol", "little": "wittwe",
}
FINAL = set(DICTIONARY.values())
NOT_ACRONYMS = {"true", "null", "for"}
STUTTER_EVERY = 15

DOUBLE_LIQUID = re.compile(r"(?<=[aeiou])(ll|rr)(?=[aeiouy])", re.I)
LAST_LIQUID = re.compile(
    r"(?<!^)(?<!w)(?<=[aeiouy])([rl])(?!\1)(?!w)"
    r"(?![a-z]*(?<=[aeiouy])([rl])(?!\2)(?!w))", re.I)
ONSET_R = re.compile(r"(?<=[bcdfghjkmnpqstvz])r(?=[aeiouy])", re.I)
NY = re.compile(r"(?<![nkg])n(?=[aou])", re.I)

SUBTOKEN = re.compile(r"[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[0-9]+")
STUTTER_PREFIX = re.compile(r"^([A-Za-z])-(?=\1)", re.I)
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

SCANNER = re.compile(r"""
    (?P<comment>//[^\n]*|/\*[\s\S]*?\*/|\#[^\n]*)
  | (?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
  | (?P<cat>\*purrs\*|(?<![A-Za-z0-9_])(?:""" + SOUND_PATTERN + r"""))
  | (?P<number>\d[\w.]*)
  | (?P<ident>(?:(?i:(?P<lead>[a-z])-(?=(?P=lead))))?[A-Za-z_][A-Za-z0-9_]*)
""", re.VERBOSE)


def _liquid(match):
    return "".join("W" if c.isupper() else "w" for c in match.group())


LEVELS = {"smol": 1, "uwu": 2, "sugoi": 3}


def uwufy_word(word, level=2):
    """Rewrite one sub-token. One sound change per word below level 3."""
    low = word.lower()
    if not any(c.isalpha() for c in word):
        return word
    if level >= 2 and low in DICTIONARY:
        found = DICTIONARY[low]
        if word.isupper():
            return found.upper()
        return found.capitalize() if word.istitle() else found
    if low in FINAL or (word.isupper() and len(word) <= 4 and low not in NOT_ACRONYMS):
        return word

    out, changed = word, 0
    if "w" not in low[1:]:  # uwufy once: colow must not become cowow
        out, changed = DOUBLE_LIQUID.subn(_liquid, word, count=1)
        if not changed and sum(c in "rl" for c in low) <= 2:
            out, changed = ONSET_R.subn(_liquid, word, count=1)
        if not changed:
            out, changed = LAST_LIQUID.subn(_liquid, word)
    if level >= 3 or (level == 2 and not changed and "w" not in low[1:]):
        capital = "Y" if word.isupper() else "y"
        out = NY.sub(lambda m: m.group() + capital, out, count=1)
    return out


def uwufy_identifier(name, level=2):
    """Split snake_case / camelCase, rewrite each word, rejoin."""
    segments = []
    for segment in name.split("_"):
        parts = SUBTOKEN.findall(segment)
        if "".join(parts) != segment:
            parts = [segment]
        segments.append("".join(uwufy_word(p, level) for p in parts))
    return "_".join(segments)


def uwufy_text(text, level=2, seen=None, end=True):
    """Uwufy prose. `seen` counts words across the pieces of one string; `end`
    says whether this is the last piece."""
    seen = [0, False] if seen is None else seen

    def rewrite(match):
        token = uwufy_identifier(match.group(), level)
        if level < 3:
            return token
        seen[0] += 1
        seen[1] = seen[1] or seen[0] % STUTTER_EVERY == 0
        before = match.string[max(0, match.start() - 2):match.start()]
        already = len(before) == 2 and before[1] == "-" and before[0].lower() == token[0].lower()
        if seen[1] and not already and (stuttered := stutter(token)):
            seen[1] = False
            return stuttered
        return token

    out = IDENTIFIER.sub(rewrite, text)
    return out + " >w<" if level >= 3 and end and out.endswith("!") else out


def stutter(token):
    """`retuwn` -> `r-retuwn`. Returns None if the token is not eligible."""
    if len(token) >= 3 and token.isalpha() and "-" not in token:
        return f"{token[0]}-{token}"
    return None


def strip_stutter(name):
    """Remove at most one leading stutter, for comparing names."""
    return STUTTER_PREFIX.sub("", name, count=1)


def scan(source):
    """Yields (kind, text) covering the whole source."""
    i, previous = 0, None
    while i < len(source):
        string = stutter_string_at(source, i, previous)
        match = None if string else SCANNER.match(source, i)
        if string:
            kind, text = "string", string.group()
        elif match:
            kind, text = match.lastgroup, match.group()
        else:
            kind, text = "other", ":3" if source.startswith(":3", i) else (
                "=>" if source.startswith("=>", i) else source[i])
        yield kind, text, previous
        if kind != "comment" and not text.isspace():
            previous = text
        i += len(text)


def _placeholders(literal, rewrite):
    """Apply `rewrite` to the code inside a quoted string's {placeholders}."""
    out, i = [], 0
    while i < len(literal):
        if literal.startswith(("{{", "}}"), i):
            out.append(literal[i:i + 2])
            i += 2
            continue
        end = placeholder_end(literal, i) if literal[i] == "{" else -1
        if end < 0:
            out.append(literal[i])
            i += 1
        else:
            out.append("{" + rewrite(literal[i + 1:end]) + "}")
            i = end + 1
    return "".join(out)


def preprocess(source):
    """Rewrite the names and keywords of a whole source file. Every 15th one arms
    a stutter, which the next keyword at the start of a statement takes."""
    seen, pending = 0, False

    def rewrite(code, top):
        nonlocal seen, pending
        out = []
        for kind, text, previous in scan(code):
            if kind == "string" and text[0] in "\"'":
                text = _placeholders(text, lambda inner: rewrite(inner, False))
            elif kind == "ident":
                seen += 1
                if seen % STUTTER_EVERY == 0:
                    pending = True
                text = uwufy_identifier(text)
                if (pending and top and previous in STATEMENT_START
                        and text in KEYWORDS | BUILTINS and (stuttered := stutter(text))):
                    pending, text = False, stuttered
            out.append(text)
        return "".join(out)

    return add_sounds(rewrite(source, True))


def add_sounds(source):
    """Put every scheduled cat sound where it belongs, replacing misplaced ones."""
    pieces = []
    for kind, text, _ in scan(source):
        if kind == "cat" and text != "*purrs*":
            if pieces and pieces[-1] in (" ", "\t"):
                pieces.pop()
            continue
        pieces.extend(text if text.isspace() else [text])
    seen, out = 0, []
    for kind, text, _ in scan("".join(pieces)):
        out.append(text)
        if kind == "ident":
            seen += 1
            if sound_at(seen):
                out.append(f" {sound_at(seen)}")
    return "".join(out)


def is_uwu(name):
    """May `name` be used as an identifier? Yes if the rules leave it alone."""
    return uwufy_identifier(name) == name
