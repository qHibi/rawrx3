"""Overflow, several nyames, nyew, string methods, map, foweach and fwiends."""
import pytest

from conftest import compile_error


def out(run, source):
    done = run(source)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_overflow_is_a_panic_unless_allowed(run):
    body = "fn main() {\n x: u8 = 0 :3\n x-- :3\n pwint(x) :3\n}\n"
    assert "ovewflow" in run(body).stderr
    assert out(run, 'pwease "ALLOW_OVERFLOW" :3\n' + body) == "255\n"


def test_wrapping_signed_math(run):
    source = """pwease "ALLOW_OVERFLOW" :3
x = 2147483647 :3
x++ :3
pwint(x, minyus x, x divide minyus 1, x moduwo minyus 1) :3
"""
    assert out(run, source) == "-2147483648 -2147483648 -2147483648 0\n"


def test_increment_on_elements_and_fields(run):
    source = """stwuct C { n: i32 }
c = C { n: 1 } :3
c.n++ :3
a = [5] :3
a[0]-- :3
m = {"{1}": 1.5} :3
m["{1}"]++ :3
pwint(c.n, a, m) :3
"""
    assert out(run, source) == "2 [4] {1: 2.5}\n"


def test_several_nyames(run):
    source = """a, b = 1, 2 :3
a, b = b, a :3
c, d = 0 :3
pwint(a, b, c, d) :3
"""
    assert out(run, source) == "2 1 0 0\n"


def test_result_splits_into_value_and_error(run):
    source = """fn hawf(x: i32) -> Result<i32, str> {
    if x moduwo 2 == 0 { retuwn Ok(x divide 2) :3 }
    retuwn Err(o-odd~) :3
}
fn main() {
    a, ewwow = hawf(4) :3
    b, oops = hawf(3) :3
    pwint(a, ewwow, b, oops) :3
}
"""
    assert out(run, source) == "2 NYone 0 Some(odd)\n"


@pytest.mark.parametrize("source, part", [
    ("a, b, c = 1, 2 :3", "3 nyames but 2 vawues"),
    ("x = 1 :3\nx.contains(x) :3", "no method"),
    ("x = nyew i32() :3", "can't make a nyew"),
    ("x = nyew List<str>.zewos(3) :3", "zewos needs nyumbews"),
    ("for a, b in [1] { pass :3 }", "gives 1 nyame(s)"),
    ('x = str.contains(1, "?") :3', "needs a str fiwst"),
    ("x = [1].map(fn(a) { pass :3 }) :3", "has to retuwn something"),
    ("fn f(x: i32) { retuwn f(x) :3 }", "befowe its retuwn type is known"),
])
def test_mistakes(source, part):
    assert part in compile_error(source)


def test_a_stutter_that_lost_its_tilde():
    assert "f-fiwe~" in compile_error("fn take(x: str) { pass :3 }\ntake(f-fiwe) :3")


def test_nyew(run):
    source = """stwuct Bag { items: List<i32>, nyame: str, size: i32 }
fn main() {
    a = nyew Bag() :3
    a.items.push(1) :3
    b = nyew Bag([2], b-b~, 3) :3
    m = nyew HashMap<u16, u16>() :3
    m[1] = 2 :3
    pwease z = nyew List<u8>.zewos(3) :3
    pwint(a.items, a.size, b.items, b.size, m, z) :3
}
"""
    assert out(run, source) == "[1] 0 [2] 3 {1: 2} [0, 0, 0]\n"


def test_stack_and_queue(run):
    source = """fwom n-nya.cowwections~ impowt { Stack, Queue } :3
fwom n-nya.itewators~ impowt range :3
fn main() {
    s = nyew Stack<i32>() :3
    q = nyew Queue<i32>() :3
    for i in range(3) { s.push(i) :3
        q.push(i) :3 }
    pwint((s.pop) *purrs*, (s.peek) *purrs*, (s.size) *purrs*) :3
    pwint((q.pop) *purrs*, (q.pop) *purrs*, (q.pop) *purrs*, (q.is_empty) *purrs*) :3
}
"""
    assert out(run, source) == "2 1 2\n0 1 2 Twue\n"


def test_popping_an_empty_stack(run):
    done = run("""fwom n-nya.cowwections~ impowt Stack :3
s = nyew Stack<i32>() :3
pwint((s.pop) *purrs*) :3""")
    assert done.returncode == 101 and "empty Stack" in done.stderr


def test_string_methods(run):
    source = """s = a-a-b-c~ :3
pwint(s.contains("-"), s.repwace("-", "+"), str.repwace(s, "-", "")) :3
pwint(s.find(b-b~), s.count("-"), s.split("-"), s.stawts_with(a-a~), s.ends_with(c-c~)) :3
pwint((s.uppew) *purrs*, str.uppew(s), s.charAt(2), s.chaw_at(0), ("  {1}  ".twim) *purrs*) :3
"""
    assert out(run, source) == ("Twue a+b+c abc\n2 2 [a, b, c] Twue Twue\n"
                                "A-B-C A-B-C b a 1\n")


def test_character_codes(run):
    source = """e = é-é€~ :3
pwint((e.chaw_code) *purrs*, e.charAt(1), (8364.chaw) *purrs*) :3
"""
    assert out(run, source) == "233 € €\n"


def test_map_and_filter(run):
    source = """fwom n-nya.itewators~ impowt map, fiwtew :3
fn double(x: any) { retuwn x plus x :3 }
fn smol(x: i32) -> boow { retuwn x < 3 :3 }
a = [1, 2, 3] :3
pwint(map(a, double), a.map(double), fiwtew(a, smol), List.fiwtew(a, smol)) :3
w = h-hewwo~ :3
pwint(w.fiwtew(fn(c) { retuwn c != w-w~ :3 }), w.map(double).join(".")) :3
"""
    assert out(run, source) == ("[2, 4, 6] [2, 4, 6] [1, 2] [1, 2]\n"
                                "heo hh.ee.ww.ww.oo\n")


def test_loops(run):
    source = """fwom n-nya.itewators~ impowt enumewate :3
foweach (i: u16, c: chawacter in enumewate(a-ab~)) { pwint(i, c) :3 }
for k, v in {"{1}": 2} { pwint(k, v) :3 }
foweach (c in h-hi~) { pwint(c) :3 }
"""
    assert out(run, source) == "0 a\n1 b\n1 2\nh\ni\n"


def test_match_without_case(run):
    source = """fn nyame(x: i32) {
    match x {
        1 => retuwn "!" ,
        2 => { retuwn "?" :3 }
        _ => retuwn "."
    }
}
pwint(nyame(1), nyame(2), nyame(3)) :3
"""
    assert out(run, source) == "! ? .\n"


def test_choosing_and_passing_on(run):
    source = """fn get(x: int) -> Result<int, str> { retuwn x > 0 ? Ok(x) : Err(n-no~) :3 }
fn use(x: int) -> Result<int, str> {
    v = get(x)? :3
    retuwn Ok(v > 1 ? v : v plus 10) :3
}
pwint(use(1), use(5), use(0)) :3
"""
    assert out(run, source) == "Ok(11) Ok(5) Err(no)\n"


def test_retuwn_type_can_be_left_out(run):
    source = """x: int = 4 :3
fn get() { retuwn x :3 }
stwuct P { n: int }
impl P { fn twice(sewf) { retuwn sewf.n plus sewf.n :3 } }
p = P { n: get() } :3
pwint((p.twice) *purrs*, P.twice(p)) :3
"""
    assert out(run, source) == "8 8\n"
