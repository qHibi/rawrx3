"""Cat sounds, *purrs* calls and stuttering strings."""
import re

import pytest
from conftest import compile_error

from rawrx3.cli import main
from rawrx3.compiler import compile_source
from rawrx3.errors import RawrError
from rawrx3.lexer import lex
from rawrx3.sounds import SOUNDS, sound_at
from rawrx3.uwufy import add_sounds, preprocess

SCHEDULE = [11, 23, 41, 59, 73, 97, 109, 137, 157, 179, 197]
CAT = "stwuct Cat { }\nimpl Cat { fn meow(sewf) -> str { retuwn u\"mew\" :3 }\n" \
      "fn eat(sewf, n: i32) -> i32 { retuwn n :3 }\nfn new() -> Sewf { retuwn Cat { } :3 } }\nc = Cat { } :3\n"


def lines(n):
    """n statements with one name each."""
    return "".join("x = 1 :3\n" for _ in range(n))


def test_schedule():
    assert [n for n in range(1, 200) if sound_at(n)] == SCHEDULE
    assert {sound_at(n) for n in SCHEDULE} <= set(SOUNDS)


@pytest.mark.parametrize("n", SCHEDULE)
def test_add_sounds_places_each_sound(n):
    out = add_sounds(lines(n))
    assert out.splitlines()[n - 1] == f"x {sound_at(n)} = 1 :3"
    lex(out)


@pytest.mark.parametrize("n", [1, 10, 12, 13, 17, 19, 29])
def test_no_sound_elsewhere(n):
    assert sound_at(n) is None


def test_missing_sound():
    with pytest.raises(RawrError) as caught:
        lex(lines(11))
    assert caught.value.pos == (11, 1)
    assert f"needs '{sound_at(11)}'" in caught.value.msg


@pytest.mark.parametrize("sound", SOUNDS)
def test_only_the_right_sound_counts(sound):
    source = lines(10) + f"x {sound} = 1 :3"
    if sound == sound_at(11):
        lex(source)
    else:
        with pytest.raises(RawrError):
            lex(source)


@pytest.mark.parametrize("sound", SOUNDS)
def test_sound_out_of_place(sound):
    with pytest.raises(RawrError, match="due here"):
        lex(f"x {sound} = 1 :3")


def test_add_sounds_is_stable_and_repairs():
    good = add_sounds(lines(30))
    assert add_sounds(good) == good
    assert add_sounds("Meow " + good.replace(" " + sound_at(11), "")) .strip() == good.strip()


def test_strings_and_comments_are_not_counted_or_edited():
    noise = '// Meow Purr *purrs*\ns = u"Nya! Meow" :3\n'
    assert add_sounds(noise) == noise


def test_preprocessor_output_has_its_sounds():
    lex(preprocess("value = 1 :3\n" * 60))


@pytest.mark.parametrize("source, expected", [
    ('pwint((c.meow) *purrs*) :3', "mew\n"),
    ('pwint(c.eat(3)) :3', "3\n"),
    ('d = Cat.new() :3\npwint((d.meow) *purrs*) :3', "mew\n"),
    ('pwint(len((c.meow) *purrs*)) :3', "3\n"),
    ('x = Some(Some(2)) :3\npwint((((x.unwrap) *purrs*).unwrap) *purrs*) :3', "2\n"),
])
def test_purring_calls(run, source, expected):
    assert run(CAT + source).stdout == expected


@pytest.mark.parametrize("source, hint", [
    ("c.meow() :3", "write (c.meow) *purrs*"),
    ("x = Some(1) :3\nx.unwrap() :3", "write (x.unwrap) *purrs*"),
    ("cs = [c] :3\ncs[0].meow() :3", "write (cs[0].meow) *purrs*"),
    ("x = c.meow *purrs* :3", "in parentheses"),
    ("(c.eat) *purrs* :3", "write c.eat(...)"),
    ("(Cat.new) *purrs* :3", "write Cat.new()"),
    ("f = fn() { } :3\n(f) *purrs* :3", "in parentheses"),
])
def test_purr_hints(source, hint):
    assert hint in compile_error(CAT + source)


@pytest.mark.parametrize("expression, expected", [
    ('stutter "hello world" ~', "h-hewwo wowld~"),
    ('stuttew u"hello world" ~', "h-hello world~"),
    ('stutter u"Hello" ~', "H-Hello~"),
    ('stutter u"42 cats" ~', "42 cats~"),
    ('stutter u"" ~', "~"),
    ('stutter u"a" plus u"b" ~', "a-ab~"),
    ('stutter stutter u"hi" ~ ~', "h-h-hi~~"),
])
def test_stutter_strings(run, expression, expected):
    assert run(f"pwint({expression}) :3").stdout == expected + "\n"


@pytest.mark.parametrize("source, part", [
    ('x = stutter u"a" :3', "expected '~'"),
    ("x = stutter 1 ~ :3", "type mismatch"),
    ('x = u"a" ~ :3', "missing ':3'"),
])
def test_stutter_errors(source, part):
    assert part in compile_error(source)


def test_nya_command_fixes_a_file(tmp_path):
    path = tmp_path / "a.rawr"
    path.write_text(lines(25), encoding="utf-8")
    assert main(["check", str(path)]) == 1
    assert main(["nya", str(path), "-o", str(path)]) == 0
    assert main(["check", str(path)]) == 0
