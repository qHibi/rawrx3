"""The kawaii uwu sugoi ruleset (see docs/uwufy.md). Deterministic, no randomness.

`runtime.hpp` has a C++ port of `uwufy_text` for the `uwu()` built-in; the
tests check that both agree.
"""
import itertools
import re
from functools import lru_cache

from .sounds import SOUND_PATTERN, sound_at
from .words import (BUILTINS, KEYWORDS, STATEMENT_START, placeholder_end,
                    stutter_string_at)

DICTIONARY = {
    "you": "chu", "your": "chur", "the": "da", "this": "dis", "that": "dat",
    "what": "wut", "love": "wuv", "please": "pwease", "small": "smol", "little": "wittwe",
}
STUTTER_EVERY = 15

DOUBLE_LIQUID = re.compile(r"(?<=[aeiou])(ll|rr)(?=[aeiouy])", re.I)
NY = re.compile(r"(?<![nkg])n(?=[aou])", re.I)
VOWELS = "aeiouy"
ONSET_CONS = set("bcdfgkpstvz")
DIGRAPH_TAILS = {"th", "sh", "ph"}
AMBIGUOUS_4_CL = {"grow", "brew", "crow", "draw", "flea", "free", "glow", "pray", "prod", "slow", "tray"}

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


def _min_gap(length):
    return 4 if length <= 5 else 3 if length <= 8 else 2


def _onset(low, i):
    """Is low[i] a liquid followed by a vowel that may break the minimum gap?"""
    if i <= 0 or i + 1 >= len(low):
        return False
    ch, prev, nxt = low[i], low[i - 1], low[i + 1]
    if ch not in ("r", "l") or nxt not in VOWELS or prev == "w":
        return False
    return prev in VOWELS or prev in ONSET_CONS or (i >= 2 and low[i - 2:i] in DIGRAPH_TAILS)


def _in_l_v_r_vv(low, i):
    """Is position i the l or r of a span like 'lorie'?"""
    return any(
        start >= 0 and start + 4 < len(low) and low[start] == "l" and low[start + 1] in VOWELS
        and low[start + 2] == "r" and low[start + 3] in VOWELS and low[start + 4] in VOWELS
        for start in (i, i - 2))


def _eligible(low, i):
    ch = low[i]
    if i == 0 or ch not in ("r", "l") or (i == len(low) - 1 and ch == "r"):
        return False
    prev, nxt = low[i - 1], low[i + 1] if i + 1 < len(low) else ""
    if prev in ("w", "l", "r") or nxt in ("w", "l", "r"):
        return False
    if ch == "l" and nxt not in VOWELS and "r" in low:
        return False
    if _in_l_v_r_vv(low, i):
        return False
    if prev in VOWELS:
        return True
    if ch == "r" and nxt and nxt in VOWELS and (
            len(low) >= 5 or (len(low) == 4 and low not in AMBIGUOUS_4_CL)):
        return prev in ONSET_CONS or (i >= 2 and low[i - 2:i] in DIGRAPH_TAILS)
    return False


def _liquids(word):
    """Step 3.4: right to left, within a length-scaled budget."""
    low = word.lower()
    budget, gap = 1 if len(word) < 7 else 2, _min_gap(len(word))
    chars, edited = list(word), []
    for i in reversed([i for i in range(len(word)) if _eligible(low, i)]):
        if len(edited) >= budget:
            break
        override = (bool(edited) and abs(i - edited[-1]) == 2
                    and _onset(low, i) and _onset(low, edited[-1]))
        if not override and any(abs(i - other) < gap for other in edited):
            continue
        chars[i] = "W" if chars[i].isupper() else "w"
        edited.append(i)
    return "".join(chars), len(edited)


def uwufy_word(word, level=2):
    """Rewrite one sub-token (docs/uwufy.md section 3). Level 1 skips the
    dictionary and ny; level 3 adds ny even after a liquid changed."""
    low = word.lower()
    if not any(c.isalpha() for c in word):
        return word
    if level >= 2 and low in DICTIONARY:
        found = DICTIONARY[low]
        if word.isupper():
            return found.upper()
        return found.capitalize() if word.istitle() else found
    if word.isupper() and len(word) <= 4:
        return word

    out, changed = word, 0
    if len(word) > 2:  # the short-word floor is for liquids; `no` still becomes `nyo`
        out, changed = DOUBLE_LIQUID.subn(_liquid, word)
        if not changed:
            out, changed = _liquids(word)
    if level >= 3 or (level == 2 and not changed):
        out = NY.sub(lambda m: m.group() + ("Y" if m.group().isupper() else "y"), out, count=1)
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
    """Rewrite the names and keywords of a whole source file (steps 1-5)."""
    seen, pending = 0, False

    def rewrite(code):
        nonlocal seen, pending
        out, at = [], 0
        for kind, text, previous in scan(code):
            at += len(text)
            if kind == "string" and text[0] in "\"'":
                text = _placeholders(text, rewrite)
            elif kind == "ident":
                seen += 1
                if seen % STUTTER_EVERY == 0:
                    pending = True
                text = uwufy_identifier(text)
                # before a `~` on the same line, `x-x` would read as a stutter string
                safe = "~" not in code[at:].split("\n")[0] or (
                    previous in STATEMENT_START and text in KEYWORDS | BUILTINS)
                if pending and safe and (stuttered := stutter(text)):
                    pending, text = False, stuttered
            out.append(text)
        return "".join(out)

    return add_sounds(rewrite(source))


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


@lru_cache(maxsize=4096)
def _word_is_uwu(word):
    """Can the ruleset produce `word`? colow comes from color, for example."""
    if word.lower() in DICTIONARY.values() or uwufy_word(word) == word:
        return True
    for base in {word, re.sub(r"(?<=[nN])[yY](?=[aouAOU])", "", word)}:
        slots = [("w", "r", "l") if c == "w" else ("W", "R", "L") if c == "W" else (c,) for c in base]
        if sum(len(s) > 1 for s in slots) > 8:
            continue
        if any(uwufy_word("".join(c)) == word for c in itertools.product(*slots)):
            return True
    return False


def is_uwu(name):
    """May `name` be used as an identifier?"""
    if uwufy_identifier(name) == name:
        return True
    for segment in name.split("_"):
        parts = SUBTOKEN.findall(segment)
        if "".join(parts) != segment:
            parts = [segment]
        if not all(map(_word_is_uwu, parts)):
            return False
    return True
