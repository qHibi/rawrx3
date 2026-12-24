import pytest
from conftest import compile_error

from rawrx3.compiler import compile_source
from rawrx3.errors import RawrError
from rawrx3.lexer import KEYWORDS, RENAMED, lex
from rawrx3.uwufy import uwufy_identifier


@pytest.mark.parametrize("plain", """False True None and as assert break case continue elif else
    for fn global if in is match not or pass return while struct dyn impl import from
    plus minus multiply divide modulo""".split())
def test_every_keyword_follows_the_ruleset(plain):
    assert uwufy_identifier(plain) in KEYWORDS


@pytest.mark.parametrize("old, new", RENAMED.items())
def test_old_spellings_point_at_new_ones(old, new):
    assert compile_error(f"{old} = 1 :3") == f"'{old}' is now spelled '{new}'"


@pytest.mark.parametrize("bad, good", [
    ("return", "retuwn"), ("color", "colow"), ("None", "NYone"), ("not", "nyot"),
    ("minus", "minyus"), ("continue", "continyue"), ("global", "globaw"), ("name", "nyame"),
])
def test_plain_names_get_a_hint(bad, good):
    assert compile_error(f"{bad} = 1 :3") == f"'{bad}' is not uwu enough, use '{good}' instead"


@pytest.mark.parametrize("source, part", [
    ("x = 1 + 2 :3", "use 'plus'"),
    ("x = 1 - 2 :3", "use 'minyus'"),
    ("x = 1 * 2 :3", "use 'muwtiply'"),
    ("x = 1 / 2 :3", "use 'divide'"),
    ("x = 1 % 2 :3", "use 'moduwo'"),
    ('x = "oops :3', "unterminated string"),
    (r'x = "\q" :3', "unknown escape"),
    ("x = @ :3", "unexpected"),
    ("def = 1 :3", "use 'fn'"),
    ("class = 1 :3", "use 'stwuct + impl'"),
    ("with = 1 :3", "resewved"),
    ("x = 1", "missing ':3'"),
    ("fn main() { x = 1 :3", "missing '}'"),
    ("x = ( :3", "expected an expwession"),
    ("x = y :3", "unknown vawiable 'y'"),
    ("y() :3", "unknown function"),
    ("x: Missing = 1 :3", "unknown type"),
    ("x = 1 :3\nx: i32 = 2 :3", "awready declawed"),
    ('x = 1 :3\nx = "s" :3', "type mismatch"),
    ("x: u8 = 300 :3", "does not fit in u8"),
    ("x = 1 plus 2.5 :3", "needs matching types"),
    ("x = [] :3", "can't infew"),
    ("x = NYone :3", "can't infew"),
    ("if 1 { }", "condition must be boow"),
    ("bweak :3", "outside of a loop"),
    ("continyue :3", "outside of a loop"),
    ("retuwn :3", "outside of a function"),
    ("fn f() -> i32 { }\nf() :3", "evewy path"),
    ("fn f() { }\nfn f() { }", "defined twice"),
    ("fn f(a: i32) { }\nf() :3", "takes 1 awgument"),
    ("fn pwint() { }", "buiwt-in"),
    ("hits = 0 :3\nfn f() { hits = 1 :3 }", "globaw hits :3"),
    ("fow i in 5 { }", "can't itewate"),
    ("match 1 { case 1 => pass :3 }", "does not covew"),
    ("x = 1 :3\nx.go() :3", "has no method"),
    ("stwuct A { v: i32 }\na = A { } :3", "needs exactly"),
    ("x = 1 :3\ny = x.v :3", "has no fiewd"),
    ("impowt missing :3", "can't impowt"),
    ("x = 1 :3\nimpowt shapes :3", "top of the file"),
])
def test_errors(source, part):
    assert part in compile_error(source)


def test_error_position_and_caret():
    source = "x = 1 :3\n  y = color :3"
    with pytest.raises(RawrError) as caught:
        compile_source(source)
    assert caught.value.pos == (2, 7)
    rendered = caught.value.render(source, "a.rawr")
    assert rendered.splitlines()[0].startswith("a.rawr:2:7: uwu oh no:")
    assert rendered.splitlines()[-1] == "        ^"


@pytest.mark.parametrize("source", [
    "r-retuwn", "fn f() -> i32 { r-retuwn 1 :3 }",
    'x = 1 :3\np-pwint(x) :3', "v-vawue = 1 :3\npwint(vawue) :3",
])
def test_stutters_are_accepted(source):
    assert [t.value for t in lex(source)] == [t.value for t in lex(source.replace("r-r", "r").replace("p-p", "p").replace("v-v", "v"))]


@pytest.mark.parametrize("literal, expected", [
    ('"Hello World"', "Hewwo Wowld"), ('u"Hello World"', "Hello World"),
    (r'"really\nreally"', "reawwy\nreawwy"), (r'"\r\t\0\\"', "\r\t\0\\"),
])
def test_string_literals(literal, expected):
    assert lex(literal)[0].value == expected
