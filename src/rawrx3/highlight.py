"""Syntax highlighting for rawrx3, themed through pygments (catppuccin by default)."""
from pygments.lexer import RegexLexer, bygroups, words
from pygments.styles import get_style_by_name
from pygments.token import (Comment, Keyword, Name, Number, Operator, Punctuation,
                            String, Text, Whitespace)
from pygments.util import ClassNotFound
from rich.syntax import Syntax

from .sounds import SOUND_PATTERN
from .state import theme
from .words import BUILTINS, KEYWORDS

OPERATORS = {"plus", "minyus", "muwtiply", "divide", "moduwo", "bitand", "bitow", "bitxow", "bitnyot",
             "shift_weft", "shift_wight", "and", "or", "nyot", "in", "is", "as"}
CONSTANTS = {"Twue", "Fawse", "NYone"}
TYPES = ("boow", "str", "f32", "f64", "Any", "auto", "List", "HashMap", "Result", "Sewf", "Weak")


class RawrLexer(RegexLexer):
    name = "rawrx3"
    aliases = ["rawrx3", "rawr"]
    tokens = {"root": [
        (r"\s+", Whitespace),
        (r"(//|#).*?$", Comment.Single),
        (r"(?i)([^\s\"'~\\{}()\[\]])-(?=\1)(\\.|[^~\\\n])*~", String.Other),
        (r'"(\\.|[^"\\\n])*"', String),
        (r"'(\\.|[^'\\\n])*'", String),
        (r"\*purrs\*|" + SOUND_PATTERN, String.Symbol),
        (r":3(?!\d)", Punctuation.Marker),
        (r"(fn)(\s+)([A-Za-z_]\w*)", bygroups(Keyword, Whitespace, Name.Function)),
        (r"(stwuct|dyn)(\s+)([A-Za-z_]\w*)", bygroups(Keyword, Whitespace, Name.Class)),
        (words(sorted(CONSTANTS), suffix=r"\b"), Keyword.Constant),
        (words(sorted(OPERATORS), suffix=r"\b"), Operator.Word),
        (words(("pwease", "pwivate"), suffix=r"\b"), Keyword.Namespace),
        (words(sorted(KEYWORDS - OPERATORS - CONSTANTS), suffix=r"\b"), Keyword),
        (words(TYPES, suffix=r"\b"), Keyword.Type),
        (r"[iu](8|16|32|64|128)\b", Keyword.Type),
        (words(sorted(BUILTINS - set(TYPES)), suffix=r"\b"), Name.Builtin),
        (r"\d[\w.]*", Number),
        (r"[A-Za-z_]\w*", Name),
        (r"->|=>|==|!=|<=|>=|[<>=?~]", Operator),
        (r"[{}()\[\],.:;]", Punctuation),
        (r".", Text),
    ]}


def syntax(code, language="rawrx3"):
    """A rich renderable of `code` in the configured theme."""
    style = theme()
    try:
        get_style_by_name(style)
    except ClassNotFound:
        style = "catppuccin-mocha"
    return Syntax(code, RawrLexer() if language == "rawrx3" else language, theme=style,
                  background_color="default", word_wrap=True)


def line(text):
    """One line of rawrx3 as styled text, for error messages."""
    out = syntax(text).highlight(text)
    out.rstrip()
    return out
