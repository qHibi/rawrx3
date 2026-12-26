"""Bugs that wwiting a chess engine found."""
from rawrx3.compiler import compile_source
from rawrx3.fixer import fix_source
from rawrx3.errors import RawrError


def out(run, source):
    done = run(source)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_a_fiewd_cawwed_from(run):
    source = """stwuct Step { from: int, to: int }
s = Step { from: 1, to: 2 } :3
pwint(s.from, s.fwom) :3
"""
    assert out(run, source) == "1 1\n"


def test_fix_applies_the_lines_it_shows(run):
    fixed = fix_source("a = [-1, -2, (3 - 1)]\nb = \"hi\" :3\npwint(a, b) :3\n")
    assert out(run, fixed) == "[-1, -2, 2] hi\n"


def test_awgs_and_pawsing_nyumbews(run):
    source = """fwom n-nya.sys~ impowt awgs :3
pwint(len(awgs()), ("42".pawse_int) *purrs*, ("!".pawse_fwoat) *purrs*) :3
"""
    assert out(run, source) == "0 Some(42) NYone\n"


def test_says_which_file_to_wename(tmp_path):
    (tmp_path / "board.rawr").write_text("x = 1 :3\n", encoding="utf-8")
    main = tmp_path / "main.rawr"
    try:
        compile_source("impowt boawd :3\n", str(main))
    except RawrError as e:
        assert "wename board.rawr to boawd.rawr" in e.msg
    else:
        raise AssertionError("it compiled")
