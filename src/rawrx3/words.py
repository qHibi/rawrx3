"""Word lists and literal syntax shared by the lexer and the preprocessor."""
import re

KEYWORDS = {
    # uwufied Python keywords, plus fn / stwuct / dyn / impl
    "Fawse", "Twue", "NYone", "and", "as", "assewt", "bweak", "case", "continyue",
    "ewif", "ewse", "for", "fn", "globaw", "if", "in", "is", "match", "nyot",
    "or", "pass", "retuwn", "whiwe", "stwuct", "enyum", "dyn", "impl", "impowt", "fwom",
    # word operators
    "plus", "minyus", "muwtiply", "divide", "moduwo",
    "bitand", "bitow", "bitxow", "bitnyot", "shift_weft", "shift_wight",
    "pwease", "pwivate",
}
BUILTINS = {"pwint", "str", "len", "panic", "Some", "Ok", "Err", "read_line",
            "read_line_raw", "uwu", "gc_live", "range", "weak"}

# h-hello world~  is the string "hello world"
STUTTER_STRING = re.compile(r"""(?i:(?P<lead>[^\s"'~\\{}()\[\]])-(?=(?P=lead)))(?:\\.|[^~\\\n])*~""")
STUTTERED_WORD = re.compile(r"(?i:(?P<lead>[a-z])-(?=(?P=lead)))(?P<word>[A-Za-z_]\w*)")
STATEMENT_START = (None, ":3", "{", "}", "=>", "pwease", "pwivate")


def stutter_string_at(source, i, previous):
    """The stutter string starting at `i`, or None. At the start of a statement a
    stuttered keyword (`r-retuwn`) is a keyword, not the start of a string."""
    if previous in STATEMENT_START:
        word = STUTTERED_WORD.match(source, i)
        if word and word["word"] in KEYWORDS | BUILTINS:
            return None
    return STUTTER_STRING.match(source, i)


def placeholder_end(text, i):
    """`text[i]` is the `{` of a placeholder. Returns the index of its `}`, or -1."""
    depth, quote = 0, ""
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 1
        elif quote:
            quote = "" if c == quote else quote
        elif c in "\"'":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if not depth:
                return i
        i += 1
    return -1
