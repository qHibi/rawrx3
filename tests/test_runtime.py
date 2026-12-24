import pytest

# (source, expected stdout)
PROGRAMS = {
    "hello": ('x = 1 :3\npwint("Hello World {x}") :3', "Hewwo World 1\n"),
    "raw_string": ("pwint(h-hello world~) :3", "hello world\n"),
    "empty_pwint": ("pwint() :3", "\n"),
    "arithmetic": ("pwint(7 plus 2, 7 minyus 2, 7 muwtiply 2, 7 divide 2, 7 moduwo 2) :3",
                   "9 5 14 3 1\n"),
    "precedence": ("pwint(2 plus 3 muwtiply 4, (2 plus 3) muwtiply 4) :3", "14 20\n"),
    "negative": ("x = 5 :3\npwint(minyus x, minyus 7 divide 2) :3", "-5 -3\n"),
    "floats": ("pwint(1.5 plus 2.25, 7.0 divide 2.0) :3", "3.75 3.5\n"),
    "i128": ("x: u128 = 170141183460469231731687303715884105728 :3\npwint(x) :3",
             "170141183460469231731687303715884105728\n"),
    "bools": ("pwint(Twue, Fawse, nyot Twue, Twue and Fawse, Twue or Fawse) :3",
              "Twue Fawse Fawse Fawse Twue\n"),
    "comparisons": ('pwint(1 < 2, 2 <= 1, 3 == 3, 3 != 3, a-a~ < b-b~) :3',
                    "Twue Fawse Twue Fawse Twue\n"),
    "if_chain": ('x = 2 :3\nif x == 1 { pwint(o-one~) :3 } ewif x == 2 { pwint(t-two~) :3 } ewse { pwint(m-many~) :3 }',
                 "two\n"),
    "while_break": ("i = 0 :3\nwhiwe Twue { i = i plus 1 :3\nif i == 3 { bweak :3 } }\npwint(i) :3", "3\n"),
    "continyue": ("fwom n-nya.itewators~ impowt range :3\nfor i in range(6) { if i moduwo 2 == 0 { continyue :3 }\npwint(i) :3 }", "1\n3\n5\n"),
    "range_step": ("fwom n-nya.itewators~ impowt range :3\nfor i in range(5, 0, minyus 2) { pwint(i) :3 }", "5\n3\n1\n"),
    "function": ("fn doubwe(x: i32) -> i32 { retuwn x muwtiply 2 :3 }\npwint(doubwe(21)) :3", "42\n"),
    "recursion": ("fn fib(n: i32) -> i32 { if n < 2 { retuwn n :3 }\n"
                  "retuwn fib(n minyus 1) plus fib(n minyus 2) :3 }\npwint(fib(15)) :3", "610\n"),
    "main_runs_last": ('fn main() { pwint(m-main~) :3 }\npwint(t-top~) :3', "top\nmain\n"),
    "globaw": ("hits = 0 :3\nfn bump() { globaw hits :3\nhits = hits plus 1 :3 }\nbump() :3\nbump() :3\n"
               "pwint(hits) :3", "2\n"),
    "closure": ("fn countew() -> fn() -> i32 { c = 0 :3\nretuwn fn() { c = c plus 1 :3\nretuwn c :3 } :3 }\n"
                "go = countew() :3\ngo() :3\npwint(go()) :3", "2\n"),
    "generic": ('fn big<T>(a: T, b: T) -> T { if a > b { retuwn a :3 }\nretuwn b :3 }\n'
                'pwint(big(3, 9), big(a-a~, b-b~)) :3', "9 b\n"),
    "list": ("x = [3, 1, 2] :3\nx[0] = 10 :3\npwint(x, len(x), 10 in x, x.has(99)) :3",
             "[10, 1, 2] 3 Twue Fawse\n"),
    "repeat": ("x = [[0; 2]; 2] :3\nx[0][0] = 1 :3\npwint(x) :3", "[[1, 0], [0, 0]]\n"),
    "map": ('m = {a-a~: 1} :3\nm[a-a~] = 2 :3\npwint(m, m.get(b-b~), a-a~ in m) :3', "{a: 2} NYone Twue\n"),
    "struct_method": ("stwuct Box { w: i32, h: i32 }\nimpl Box { fn awea(sewf) -> i32 "
                      "{ retuwn sewf.w muwtiply sewf.h :3 } }\nb = Box { w: 2, h: 3 } :3\npwint(b, (b.awea) *purrs*) :3",
                      "Box { w: 2, h: 3 } 6\n"),
    "dyn": ('dyn Speak { fn speak(sewf) -> str :3 }\nstwuct Cat { }\n'
            'impl Speak for Cat { fn speak(sewf) -> str { retuwn m-meow~ :3 } }\n'
            'p: dyn Speak = Cat { } :3\npwint((p.speak) *purrs*) :3', "meow\n"),
    "option": ("x: i32? = NYone :3\npwint(x, x.unwrap_or(7), (x.is_some) *purrs*) :3\nx = 5 :3\npwint(x, (x.unwrap) *purrs*) :3",
               "NYone 7 Fawse\nSome(5) 5\n"),
    "result": ('fn hawf(n: i32) -> Result<i32, str> { if n moduwo 2 != 0 { retuwn Err(o-odd~) :3 }\n'
               'retuwn Ok(n divide 2) :3 }\nfn quawtew(n: i32) -> Result<i32, str> '
               '{ retuwn hawf(hawf(n)?) :3 }\nfor n in [8, 6] { match quawtew(n) { case Ok(v) => pwint(v) :3\n'
               'case Err(e) => pwint(e) :3 } }', "2\nodd\n"),
    "any": ('xs: List<Any> = [1, a-a~, Fawse] :3\nfor x in xs { match x { case n: i32 => pwint(i-int~, n) :3\n'
            'case s: str => pwint(s-str~, s) :3\ncase _ => pwint(o-other~) :3 } }', "int 1\nstr a\nother\n"),
    "weak": ("stwuct NYode { v: i32 }\nfn f() { a = NYode { v: 1 } :3\nw: Weak<NYode> = weak(a) :3\n"
             "pwint(w, (w.upgwade) *purrs*) :3 }\nf() :3", "Weak(awive) Some(NYode { v: 1 })\n"),
    "uwu_builtin": ('pwint(uwu(h-hello you~)) :3', "hewwo chu\n"),
    "str_builtin": ('pwint(str(42) plus "!") :3', "42!\n"),
    "unicode_len": ('pwint(len(h-héllo~)) :3', "5\n"),
    "stuttered_source": ('x = 1 :3\np-pwint(x) :3', "1\n"),
}


@pytest.mark.parametrize("source, expected", PROGRAMS.values(), ids=PROGRAMS.keys())
def test_program(run, source, expected):
    result = run(source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == expected


@pytest.mark.parametrize("source, message", [
    ('panic(o-oh~) :3', "panic >w< : oh"),
    ("x: i32 = 2147483647 :3\nx = x plus 1 :3", "integew ovewflow"),
    ("x: u32 = 0 :3\nx = x minyus 1 :3", "integew ovewflow"),
    ("x = 0 :3\ny = 1 divide x :3", "divided by zewo"),
    ("x = [1] :3\npwint(x[5]) :3", "out of bounds"),
    ('m = {1: 2} :3\npwint(m[3]) :3', "is not in the HashMap"),
    ("x: i32? = NYone :3\n(x.unwrap) *purrs* :3", "unwrap faiwed on NYone"),
    ("x = 300 :3\ny = x as u8 :3", "does not fit"),
    ('assewt 1 == 2, n-nope~ :3', "nope"),
    ("fwom n-nya.itewators~ impowt range :3\nfor i in range(0, 5, 0) { }", "range step is zewo"),
])
def test_panics(run, source, message):
    result = run(source)
    assert result.returncode == 101
    assert message in result.stderr


def test_read_line_uwufies_input_and_raw_does_not(run):
    result = run("fwom n-nya.sys~ impowt read_line, read_line_raw :3\npwint(read_line()) :3\npwint(read_line_raw()) :3", stdin="Hello World\nHello World\n")
    assert result.stdout == "Hewwo World\nHello World\n"


@pytest.mark.parametrize("value, color", [
    ("42", "93"), ("1.5", "93"), ('h-hi~', "95"), ("Twue", "1;92"), ("Fawse", "1;91"),
    ("NYone", "35"), ("[1]", "96"), ("Some(1)", "35"),
])
def test_pwint_colors_by_type(run, value, color):
    result = run(f"pwint({value}) :3", env={"FORCE_COLOR": "1"})
    assert result.stdout.startswith(f"\033[{color}m") and result.stdout.endswith("\033[0m\n")


def test_piped_output_is_plain(run):
    assert "\033" not in run('pwint(1, a-a~) :3').stdout


def test_no_color_wins(run):
    result = run("pwint(1) :3", env={"FORCE_COLOR": "1", "NO_COLOR": "1"})
    assert result.stdout == "1\n"


def test_panic_is_colored(run):
    result = run('panic(x-x~) :3', env={"FORCE_COLOR": "1"})
    assert result.stderr.startswith("\033[1;91mpanic")


def test_str_never_contains_color(run):
    result = run("s = str(1) :3\npwint(len(s)) :3", env={"FORCE_COLOR": "1"})
    assert result.stdout == "\033[93m1\033[0m\n"
