"""Bitwise operators, which the chess engine's zobrist keys needed."""
import pytest

from rawrx3.fixer import fix_source


def out(run, source):
    result = run(fix_source(source))
    return result.stdout


@pytest.mark.parametrize("expr, value", [
    ("12 bitand 10", "8"),
    ("12 bitow 10", "14"),
    ("12 bitxow 10", "6"),
    ("bitnyot 5", "-6"),
    ("1 shift_weft 10", "1024"),
    ("1024 shift_wight 3", "128"),
    ("(minyus 8) shift_wight 1", "-4"),
    ("1 bitow 2 bitxow 3 bitand 5", "3"),
    ("1 shift_weft 2 plus 1", "8"),
])
def test_bit_operators(run, expr, value):
    assert out(run, f"x = {expr} :3\npwint(x) :3\n") == value + "\n"


def test_compound_forms(run):
    source = """x = 6 :3
x bitand= 3 :3
x bitow= 8 :3
x bitxow= 1 :3
x shift_weft= 4 :3
x shift_wight= 1 :3
pwint(x) :3
"""
    assert out(run, source) == "88\n"


def test_unsigned_shifts_do_not_keep_a_sign(run):
    source = """x: u8 = 200 :3
pwint(x shift_wight 4, x shift_weft 1, bitnyot x) :3
"""
    assert out(run, source) == "12 144 55\n"


@pytest.mark.parametrize("count", ["64", "minyus 1"])
def test_silly_shift_counts_panic(run, count):
    result = run(fix_source(f"n = {count} :3\npwint(1 shift_weft n) :3\n"))
    assert result.returncode != 0
    assert "out of wange" in result.stderr


@pytest.mark.parametrize("symbol, word", [("^", "bitxow"), ("&", "bitand")])
def test_symbols_point_at_the_words(run, symbol, word):
    assert out(run, f"x = 6 {symbol} 3 :3\npwint(x) :3\n") == ("5\n" if word == "bitxow" else "2\n")
