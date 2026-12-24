"""The kawaii uwu sugoi ruleset (see docs/uwufy.md). Deterministic, no randomness.

`runtime.hpp` has a C++ port of `uwufy_text` for the `uwu()` built-in; the
tests check that both agree.
"""
import itertools
import re
from functools import lru_cache

from .sounds import SOUND_PATTERN, sound_at

DICTIONARY = {
    "you": "chu", "your": "chur", "the": "da", "this": "dis", "that": "dat",
    "what": "wut", "love": "wuv", "please": "pwease", "small": "smol", "little": "wittwe",
}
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
  | (?P<string>u?"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
  | (?P<cat>\*purrs\*|(?<![A-Za-z0-9_])(?:""" + SOUND_PATTERN + r"""))
  | (?P<number>\d[\w.]*)
  | (?P<ident>(?:(?i:(?P<lead>[a-z])-(?=(?P=lead))))?[A-Za-z_][A-Za-z0-9_]*)
""", re.VERBOSE)


def _liquid(match):
    return "".join("W" if c.isupper() else "w" for c in match.group())


def uwufy_word(word):
    """Step 3: rewrite one sub-token."""
    if not any(c.isalpha() for c in word):
        return word

    found = DICTIONARY.get(word.lower())
    if found:
        if word.isupper():
            return found.upper()
        return found.capitalize() if word.istitle() else found

    if word.isupper() and len(word) <= 4 and word.lower() not in NOT_ACRONYMS:
        return word

    out, changed = DOUBLE_LIQUID.subn(_liquid, word)
    if not changed:
        out, changed = LAST_LIQUID.subn(_liquid, out)
    if not changed and sum(c in "rl" for c in word.lower()) <= 2:
        out = ONSET_R.sub(_liquid, out, count=1)
    return NY.sub(lambda m: m.group() + ("Y" if m.group().isupper() else "y"), out)


def uwufy_identifier(name):
    """Steps 2 and 3: split snake_case / camelCase, rewrite each word, rejoin."""
    segments = []
    for segment in name.split("_"):
        parts = SUBTOKEN.findall(segment)
        if "".join(parts) != segment:
            parts = [segment]
        segments.append("".join(map(uwufy_word, parts)))
    return "_".join(segments)


def uwufy_text(text):
    """Uwufy every word of a piece of prose (string literals and `uwu()`)."""
    return IDENTIFIER.sub(lambda m: uwufy_identifier(m.group()), text)


def stutter(token):
    """`retuwn` -> `r-retuwn`. Returns None if the token is not eligible."""
    if len(token) >= 3 and token.isalpha() and "-" not in token:
        return f"{token[0]}-{token}"
    return None


def strip_stutter(name):
    """Remove at most one leading stutter, for comparing names."""
    return STUTTER_PREFIX.sub("", name, count=1)


def preprocess(source):
    """Rewrite the identifiers and keywords of a whole source file (steps 1-5)."""
    seen, pending = 0, False

    def rewrite(match):
        nonlocal seen, pending
        if match.lastgroup != "ident":
            return match.group()
        seen += 1
        if seen % STUTTER_EVERY == 0:
            pending = True
        token = uwufy_identifier(match.group())
        if pending and (stuttered := stutter(token)):
            pending = False
            return stuttered
        return token

    return add_sounds(SCANNER.sub(rewrite, source))


def add_sounds(source):
    """Put every scheduled cat sound where it belongs, replacing misplaced ones."""
    seen = 0

    def place(match):
        nonlocal seen
        if match.lastgroup == "cat" and match.group() != "*purrs*":
            return ""
        if match.lastgroup != "ident":
            return match.group()
        seen += 1
        sound = sound_at(seen)
        return f"{match.group()} {sound}" if sound else match.group()

    stripped = re.sub(SCANNER, lambda m: "\0" if m.lastgroup == "cat" and m.group() != "*purrs*"
                      else m.group(), source)
    return SCANNER.sub(place, re.sub(r"[ \t]?\0", "", stripped))


@lru_cache(maxsize=4096)
def _word_is_uwu(word):
    """Is `word` something the ruleset can produce? Rules are not idempotent
    (color -> colow -> cowow), so look for any word that turns into it."""
    if word.lower() in DICTIONARY.values() or uwufy_word(word) == word:
        return True
    bases = {word, re.sub(r"(?<=[nN])[yY](?=[aouAOU])", "", word)}
    for base in bases:
        slots = [(c,) if c not in "wW" else ("w", "r", "l") if c == "w" else ("W", "R", "L")
                 for c in base]
        if sum(len(s) > 1 for s in slots) > 8:
            continue
        if any(uwufy_word("".join(c)) == word for c in itertools.product(*slots)):
            return True
    return False


def is_uwu(name):
    """May `name` be used as an identifier in rawrx3 code?"""
    if uwufy_identifier(name) == name:
        return True
    for segment in name.split("_"):
        parts = SUBTOKEN.findall(segment)
        if "".join(parts) != segment:
            parts = [segment]
        if not all(map(_word_is_uwu, parts)):
            return False
    return True
