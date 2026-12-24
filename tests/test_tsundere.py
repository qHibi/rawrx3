"""Interpolation, stutter strings and the compiler's attitude."""
import pytest
from conftest import compile_error

from rawrx3.compiler import compile_source
from rawrx3.errors import RawrError
from rawrx3.lexer import lex, stutter_form
from rawrx3.tsundere import CLOSERS, OPENERS, complain


@pytest.mark.parametrize("source, expected", [
    ("pwint(h-hello world~) :3", "hello world"),
    ("a = h-hello world~ :3\npwint(a) :3", "hello world"),
    ("pwint(H-Hello~) :3", "Hello"),
    ('pwint("42 cats") :3', "42 cats"),
    ('pwint(", ") :3', ", "),
    ('pwint(len("")) :3', "0"),
    (r"pwint(a-a\~b~) :3", "a~b"),
    ("pwint(a-a~ plus b-b~) :3", "ab"),
    ("pwint([a-a~, b-b~]) :3", "[a, b]"),
    ("pwint({k-key~: 1}) :3", "{key: 1}"),
    ("pwint(h-he said \"{no}\" :3~) :3", 'he said "{no}" :3'),
    ('x = 7 :3\npwint("{x}") :3', "7"),
    ("x = 7 :3\npwint('{x} {x}') :3", "7 7"),
    ('x = 1 :3\npwint("hello {x plus 1} really") :3', "hewwo 2 reawwy"),
    ('x = 1 :3\npwint("{{x}} is {x}") :3', "{x} is 1"),
    ('pwint("{h-hello~} you") :3', "hello chu"),
    ('x = [1, 2] :3\npwint("{len(x)}: {x}") :3', "2: [1, 2]"),
    ('pwint("{Some(1)} {NONE}") :3', None),
    ('x: i32? = NYone :3\npwint("{x}") :3', "NYone"),
    ('pwint("{Twue} {uwu(h-hello~)}") :3', "Twue hewwo"),
])
def test_strings(run, source, expected):
    if expected is None:
        assert "unknown vawiable" in compile_error(source)
    else:
        assert run(source).stdout == expected + "\n"


@pytest.mark.parametrize("quote", ['"', "'"])
def test_quotes_without_braces_make_it_angry(quote):
    message = compile_error(f"x = {quote}hello{quote} :3")
    assert "{interpolation}" in message and "h-hello~" in message


@pytest.mark.parametrize("source, part", [
    ("x = ~ :3", "lonely ~"),
    ("x = 4-42 cats~ :3", "looks so dumb"),
    ('x = - hi~ :3', "looks so dumb"),
    ('x = "{}" :3', "holds nyothing"),
    ('x = "{y" :3', "nyever closed"),
    ('x = "y}" :3', "on its own"),
    ('x = "{1 2}" :3', "one expwession"),
    ('x = "{y}" :3', "unknown vawiable 'y'"),
    ("x = h-hello :3", "is not uwu enough"),
    ('x = u"a" :3', "u-strings awe gone"),
])
def test_string_complaints(source, part):
    assert part in compile_error(source)


@pytest.mark.parametrize("text", ["hello", "a~b", "x\n2", "x"])
def test_the_suggested_stutter_reads_back(text):
    assert lex(stutter_form(text))[0].value == text


@pytest.mark.parametrize("source", ["r-retuwn x :3", "{ i-if x { } }", "x :3 f-for i in x { }"])
def test_stuttered_keywords_stay_keywords(source):
    assert not any(t.kind == "str" for t in lex(source))


def test_complaints_are_predictable():
    assert complain("same") == complain("same")
    opener, closer = complain("same")
    assert opener in OPENERS and closer in CLOSERS


@pytest.mark.parametrize("source", ["x = y :3", 'x = "plain" :3', "x = 1 plus :3"])
def test_every_error_is_tsundere(source):
    with pytest.raises(RawrError) as caught:
        compile_source(source)
    lines = caught.value.render(source, "a.rawr").splitlines()
    assert any(o in lines[0] for o in OPENERS)
    assert lines[-1].strip() in CLOSERS


@pytest.mark.parametrize("level, expected", [(1, "little name"), (2, "wittwe nyame")])
def test_level_reaches_compiled_strings(level, expected):
    assert expected in compile_source('x = 1 :3\npwint("little name {x}") :3', level=level)
