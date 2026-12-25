"""New keys, itewate, compound assignment, sowt, extend, panic lines, ternaries and ??."""
import pytest
from conftest import compile_error

from rawrx3.compiler import compile_source
from rawrx3.uwufy import add_sounds


@pytest.mark.parametrize("code, out", [
    ("m = {a-a~: 1} :3\nm[b-b~] = 2 :3\nm[a-a~] = 3 :3\npwint(m) :3", "{a: 3, b: 2}\n"),
    ("m: HashMap<str, i32> = {} :3\nfor c in (b-banana~.itewate) *purrs* { m[c] = (m.get(c) ?? 0) plus 1 :3 }\n"
     "pwint(m) :3", "{b: 1, a: 3, n: 2}\n"),
    ("for c in (h-hé~.itewate) *purrs* { pwint(c) :3 }", "h\né\n"),
    ("x = 7 :3\nx plus= 3 :3\nx minyus= 1 :3\nx muwtiply= 4 :3\nx divide= 3 :3\nx moduwo= 5 :3\npwint(x) :3",
     "2\n"),
    ("s = a-a~ :3\ns plus= b-b~ :3\nxs = [1, 2] :3\nxs[1] plus= 5 :3\npwint(s, xs) :3", "ab [1, 7]\n"),
    ("stwuct A { v: i32 }\na = A { v: 1 } :3\na.v plus= 2 :3\nm = {k-k~: 1} :3\nm[k-k~] plus= 1 :3\npwint(a, m) :3",
     "A { v: 3 } {k: 2}\n"),
    ("xs = [3, 1, 2] :3\nmatch (xs.sowt) *purrs* { case Ok(s) => pwint(s, xs) :3\ncase Err(e) => pwint(e) :3 }",
     "[1, 2, 3] [3, 1, 2]\n"),
    ("xs = [b-b~, a-a~] :3\npwint((xs.sowt) *purrs*) :3", "Ok([a, b])\n"),
    ("xs = [1] :3\nmatch xs.extend([2, 3]) { case Ok(s) => pwint(s, xs) :3\ncase Err(e) => pwint(e) :3 }",
     "[1, 2, 3] [1]\n"),
    ("x = 5 :3\npwint(o-odd~ if x moduwo 2 == 1 ewse e-even~) :3", "odd\n"),
    ("x = 2 :3\npwint(o-one~ if x == 1 ewse t-two~ if x == 2 ewse m-many~) :3", "two\n"),
    ("y: i32? = NYone if Fawse ewse 4 :3\nz = NYone if Twue ewse 4 :3\nw = 4 if Fawse ewse NYone :3\npwint(y, z, w) :3",
     "Some(4) NYone NYone\n"),
    ("a: str? = NYone :3\npwint(a ?? d-Default~) :3\na = s-set~ :3\npwint(a ?? d-Default~) :3", "Default\nset\n"),
    ("a: i32? = NYone :3\nb: i32? = 2 :3\npwint(a ?? b ?? 9, a ?? a ?? 9, a ?? b) :3", "2 9 Some(2)\n"),
    ("fn f() -> i32 { pwint(c-called~) :3\nretuwn 1 :3 }\nx: i32? = 3 :3\npwint(x ?? f(), 2 if Twue ewse f()) :3",
     "3 2\n"),
    ('a: i32? = 3 :3\npwint("got {a ?? 0}") :3', "got 3\n"),
])
def test_features(run, code, out):
    assert run(code).stdout == out


@pytest.mark.parametrize("code, line", [
    ("x = [1] :3\npwint(x[3]) :3", 2),
    ("x = 0 :3\n\npwint(1 divide x) :3", 3),
    ("x = {a-a~: 1} :3\nx[b-b~] plus= 1 :3", 2),
    ("fn f() { }\nf() :3\npanic(b-boom~) :3", 3),
    ("fn f(x: i32) -> i32 {\nretuwn x :3\n}\ny = f(2147483647)\nplus 1 :3", 4),
    ("fn f(x: i32) -> i32 {\nretuwn 1 divide x :3\n}\nf(0) :3", 2),
    ("x = 2 :3\nwhiwe 4 divide x > 0 {\nx minyus= 1 :3\n}", 2),
    ("assewt Fawse :3", 1),
])
def test_panics_say_where(run, code, line):
    result = run(code)
    assert result.returncode == 101 and f"at wine:{line} :" in result.stderr, result.stderr


def test_coalesce_needs_an_optional():
    assert "nyever NYone" in compile_error("x = 1 ?? 2 :3")


def test_a_sorted_result_must_be_handled():
    assert "ignowed" in compile_error("x = [1] :3\n(x.sowt) *purrs* :3")


def test_plus_equals_gets_a_hint():
    assert "use 'plus'" in compile_error("x = 1 :3\nx += 1 :3")
