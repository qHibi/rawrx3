"""Tupwes, enyums, patterns and the stack trace."""
import pytest

from conftest import compile_error
from rawrx3.compiler import compile_source
from rawrx3.fixer import fix_source

SHAPE = "enyum Shape { Dot, Wound(int), Box(int, int) }\n"


def out(run, source):
    done = run(fix_source(source))
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_tuples(run):
    source = """fn paiw() { retuwn (1, a-a~) :3 }
p = paiw() :3
a, b = p :3
q: (int, str) = (2, b-b~) :3
pwint(p, p.0, q.1, a, b, p == (1, a-a~), Some(p)) :3
pwease for n, s in [p, q] { pwint(n, s) :3 }
"""
    assert out(run, source) == "(1, a) 1 b 1 a Twue Some((1, a))\n1 a\n2 b\n"


def test_enyums(run):
    source = SHAPE + """fn awea(s: Shape) -> int {
    match s {
        Dot => retuwn 0,
        Wound(w) if w > 9 => retuwn 999,
        Wound(w) => retuwn w muwtiply w,
        Shape.Box(a, b) => retuwn a muwtiply b,
    }
}
s = Shape.Box(2, 3) :3
pwint(awea(s), awea(Shape.Dot), awea(Shape.Wound(20)), s, Shape.Dot) :3
pwint(s == Shape.Box(2, 3), s == Shape.Dot, [s].contains(Shape.Box(2, 3))) :3
"""
    assert out(run, source) == "6 0 999 Box(2, 3) Dot\nTwue Fawse Twue\n"


def test_generic_recursive_enyum_with_methods(run):
    source = """enyum Twee<T> { Weaf, Nyode(Twee<T>, T, Twee<T>) }
impl<T> Twee<T> {
    fn size(sewf) -> int {
        match sewf {
            Weaf => retuwn 0,
            Nyode(a, _, b) => retuwn (a.size) *purrs* plus (b.size) *purrs* plus 1,
        }
    }
}
weaf: Twee<int> = Twee.Weaf :3
twee = Twee.Nyode(weaf, 4, weaf) :3
pwint((twee.size) *purrs*, twee) :3
"""
    assert out(run, source) == "1 Nyode(Weaf, 4, Weaf)\n"


def test_ranges_and_alternatives(run):
    source = """fn kind(c: chawacter) {
    match c {
        a-a~..z-z~ => retuwn w-wetter~,
        '0'..'9' | '_' => retuwn o-othew~,
        _ => retuwn "?",
    }
}
pwint(kind(q-q~), kind("7"), kind("_"), kind("!"), kind("")) :3
match (Some(3), Twue) {
    (Some(1..5), Twue) => pwint(y-yes~),
    _ => pwint(n-no~),
}
"""
    assert out(run, source) == "wetter othew othew ? ?\nyes\n"


@pytest.mark.parametrize("source, part", [
    ("match Shape.Dot { Dot => pass, Wound(_) => pass }", "what about Box(_, _)?"),
    ("match Shape.Dot { Dot => pass, Wound(_) if Twue => pass, Box(_, _) => pass }", "what about Wound(_)?"),
    ("match Shape.Dot { Dot => pass, Wound(1) => pass, Box(_, _) => pass }", "does not covew"),
    ("match Shape.Dot { Squawe => pass, _ => pass }", "has no vawiant 'Squawe'"),
    ("match Shape.Dot { Wound => pass, _ => pass }", "howds 1 vawue(s)"),
    ("match Shape.Dot { _ => pass, Dot => pass }", "never be reached"),
    ("match 1 { 5..1 => pass, _ => pass }", "backwawds"),
    ("x = Shape.Wound() :3", "howds nyothing"),
    ("x = Shape.Box(1) :3", "howds 2 vawue(s)"),
    ("t = (1, 2) :3\nt.0 = 3 :3", "can't be changed"),
    ("t = (1, 2) :3\nx = t.2 :3", "items .0 to .1"),
])
def test_mistakes(source, part):
    assert part in compile_error(fix_source(SHAPE + source))


def test_stack_trace(run):
    done = run("""stwuct C { n: int }
impl C {
    fn boom(sewf) -> int { retuwn 1 divide sewf.n :3 }
}
fn main() {
    c = C { n: 0 } :3
    pwint((c.boom) *purrs*) :3
}
""")
    assert done.returncode == 101
    lines = done.stderr.splitlines()
    assert "divided by zewo" in lines[0]
    assert "in C.boom, called fwom" in lines[1] and lines[2].strip() == "in main"
