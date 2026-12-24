import re
from pathlib import Path

import pytest

from rawrx3.uwufy import (DICTIONARY, is_uwu, preprocess, strip_stutter, stutter,
                          uwufy_identifier, uwufy_text, uwufy_word)

SPEC = (Path(__file__).parent.parent / "docs" / "uwufy.md").read_text(encoding="utf-8")
EXAMPLES = re.findall(r"^\| `(\w+)` \| `(\w+)` \|", SPEC.split("## 6.")[1], re.M)


def test_the_spec_table_was_found():
    assert len(EXAMPLES) >= 26


@pytest.mark.parametrize("word, expected", EXAMPLES)
def test_reference_examples(word, expected):
    assert uwufy_identifier(word) == expected


@pytest.mark.parametrize("word, expected", DICTIONARY.items())
def test_dictionary_and_casing(word, expected):
    assert uwufy_word(word) == expected
    assert uwufy_word(word.upper()) == expected.upper()
    assert uwufy_word(word.title()) == expected.capitalize()


@pytest.mark.parametrize("word", ["EOF", "AST", "URL", "API", "NONE", "ELSE", "T", "R", "LR"])
def test_short_acronyms_are_left_alone(word):
    assert uwufy_word(word) == word


@pytest.mark.parametrize("word, expected", [
    ("TRUE", "TWUE"), ("NULL", "NYULL"), ("FOR", "FOW"), ("RETURN", "RETUWN"),
    ("HELLO", "HEWWO"), ("COLOR", "COLOW"), ("ERROR", "EWWOR"), ("NO", "NO"),
])
def test_long_or_keyword_uppercase(word, expected):
    assert uwufy_word(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("jelly", "jewwy"), ("carrot", "cawwot"), ("really", "reawwy"), ("yellow", "yewwow"),
    ("pull", "pull"), ("err", "err"), ("furry", "fuwwy"),
])
def test_double_liquids(word, expected):
    assert uwufy_word(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("world", "wowld"), ("hair", "haiw"), ("girl", "giwl"), ("feel", "feew"),
    ("lol", "low"), ("rural", "ruraw"), ("owl", "owl"), ("lily", "liwy"),
])
def test_only_the_rightmost_liquid_changes(word, expected):
    assert uwufy_word(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("tree", "twee"), ("grow", "gwow"), ("try", "twy"), ("free", "fwee"),
    ("str", "str"), ("wrap", "wrap"), ("play", "play"), ("blue", "blue"),
])
def test_onset_r(word, expected):
    assert uwufy_word(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("name", "nyame"), ("none", "nyone"), ("menu", "menyu"), ("None", "NYone"),
    ("know", "know"), ("gnome", "gnome"), ("anna", "anna"), ("nice", "nice"), ("open", "open"),
])
def test_ny(word, expected):
    assert uwufy_word(word) == expected


@pytest.mark.parametrize("name, expected", [
    ("write_file", "write_fiwe"), ("read_error", "read_ewwor"), ("_tmp", "_tmp"),
    ("__init__", "__init__"), ("trailing_", "traiwing_"), ("myColor", "myColow"),
    ("HTTPServer", "HTTPServew"), ("color2go", "colow2go"), ("i32", "i32"),
    ("HashMap", "HashMap"), ("returnValue", "retuwnVawue"), ("a__b", "a__b"), ("_", "_"),
])
def test_identifier_splitting(name, expected):
    assert uwufy_identifier(name) == expected


@pytest.mark.parametrize("text, expected", [
    ("Hello World", "Hewwo Wowld"),
    ("you love this little thing", "chu wuv dis wittwe thing"),
    ("error: 404, not found!", "ewwor: 404, nyot found!"),
    ("", ""),
    ("!!! 123 ???", "!!! 123 ???"),
    ("café for two", "café fow two"),
])
def test_text(text, expected):
    assert uwufy_text(text) == expected


@pytest.mark.parametrize("token, expected", [
    ("retuwn", "r-retuwn"), ("Retuwn", "R-Retuwn"), ("RETUWN", "R-RETUWN"),
    ("if", None), ("write_file", None), ("i32", None), ("r-retuwn", None),
])
def test_stutter_eligibility(token, expected):
    assert stutter(token) == expected


@pytest.mark.parametrize("name, expected", [
    ("r-retuwn", "retuwn"), ("R-Retuwn", "Retuwn"), ("r-r-retuwn", "r-retuwn"),
    ("retuwn", "retuwn"), ("a-retuwn", "a-retuwn"),
])
def test_strip_stutter(name, expected):
    assert strip_stutter(name) == expected


def silent(text):
    """Drop the cat sounds, leaving the words."""
    return re.sub(r" (Nya!|Meow|Purr|Mrrp)", "", text)


def words(n, word="abc"):
    return " ".join([word] * n)


def test_every_15th_identifier_stutters():
    out = silent(preprocess(words(45))).split()
    assert [i for i, w in enumerate(out, 1) if w == "a-abc"] == [15, 30, 45]


def test_stutter_waits_for_an_eligible_token():
    out = silent(preprocess(words(14) + " if write_fiwe return abc")).split()
    assert out[14:] == ["if", "write_fiwe", "r-retuwn", "abc"]


def test_stutter_count_ignores_strings_comments_and_numbers():
    noise = '"a b c" // d e f\n /* g h */ # i j\n 0x1F 1_000 u"k" \'l m\' '
    out = preprocess(noise + words(15))
    assert out.startswith(noise)
    assert silent(out).endswith("abc a-abc")


@pytest.mark.parametrize("kept", [
    '"return color"', "// return color", "/* return\ncolor */", "# return color",
    "'return color'", r'"quo\"te return"', "-> => == != <= >= :3",
])
def test_preprocess_keeps_non_identifiers(kept):
    assert preprocess(kept) == kept


def test_preprocess_is_deterministic():
    source = "fn color(value) { return value plus 1 :3 }\n" * 20
    assert preprocess(source) == preprocess(source)


@pytest.mark.parametrize("name", [
    "retuwn", "colow", "librawy", "libwawy", "twue", "NYone", "nyame", "nyode", "chu", "chur",
    "smol", "miwwor", "r-retuwn", "read_line", "flow", "list", "range", "HashMap", "stwuct",
])
def test_accepted_names(name):
    assert is_uwu(strip_stutter(name))


@pytest.mark.parametrize("name", [
    "return", "color", "library", "true", "None", "name", "Node", "hello", "you", "love",
    "print", "struct", "my_color", "returnValue",
])
def test_rejected_names(name):
    assert not is_uwu(name)


@pytest.mark.parametrize("word", sorted(set(re.findall(r"[A-Za-z_]+", SPEC))))
def test_whatever_the_rules_produce_is_accepted(word):
    assert is_uwu(uwufy_identifier(word))
