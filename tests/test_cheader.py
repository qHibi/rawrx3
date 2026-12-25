"""Calling C++ functions from incwuded headers."""
import pytest

from rawrx3.cheader import functions
from rawrx3.compiler import compile_source
from rawrx3.errors import RawrError
from rawrx3.fixer import fix_source
from rawrx3.uwufy import add_sounds

HEADER = r'''#pragma once
#include <string>
#include <vector>
// int commented(int a);
#define SCALE 3
static const char* NOTE = "int fake(int) {";
inline int triple(int x) { return x * SCALE; }
double half(double value) { return value / 2; }
inline std::string shout(const std::string& text, int times = 1) {
    std::string out;
    for (int i = 0; i < times; ++i) out += text + "!";
    return out;
}
const char* version() noexcept { return "v1"; }
unsigned long long total(const std::vector<long long>& xs) {
    unsigned long long n = 0;
    for (auto x : xs) n += x;
    return n;
}
std::vector<std::string> words() { return {"a", "b"}; }
extern "C" { bool multiply_is_even(long n) { return n % 2 == 0; } }
void shrug() {}
namespace hidden { int secret() { return 1; } }
struct Box { int get() { return 1; } };
template <class T> T same(T x) { return x; }
void grow(int& x) { ++x; }
'''


def test_signatures():
    found = functions(HEADER)
    assert set(found) == {"triple", "half", "shout", "version", "total", "words",
                          "multiply_is_even", "shrug", "grow"}
    assert found["shout"][0].required == 1
    assert "int&" in found["grow"][0].problem


def source_in(tmp_path, code):
    (tmp_path / "helpew.hpp").write_text(HEADER, encoding="utf-8")
    return 'pwease incwude "helpew.hpp"\n' + code, str(tmp_path / "a.rawr")


@pytest.mark.parametrize("code, out", [
    ("pwint(triple(4), half(5.0)) :3", "12 2.5\n"),
    ("pwint(shout(h-hi~), shout(y-yo~, 2)) :3", "hi! yo!yo!\n"),
    ("pwint(vewsion_is(), total([1, 2, 3]), words()) :3\nfn vewsion_is() -> str { retuwn version() :3 }",
     "v1 6 [a, b]\n"),
    ("shrug() :3\npwint(multiply_is_even(4)) :3", "Twue\n"),
])
def test_calls(tmp_path, run, code, out):
    source, path = source_in(tmp_path, code)
    assert run(source, path=path).stdout == out


@pytest.mark.parametrize("code, part", [
    ("x = 1 :3\ngrow(x) :3", "no type fow 'int& x'"),
    ("triple() :3", "takes 1 awgument"),
    ("triple(a-a~) :3", "type mismatch"),
])
def test_bad_calls(tmp_path, code, part):
    source, path = source_in(tmp_path, code)
    with pytest.raises(RawrError) as caught:
        compile_source(add_sounds(source), path)
    assert part in caught.value.msg


def test_fix_keeps_cpp_names():
    assert "multiply_is_even(2)" in fix_source("multiply_is_even(2) :3", {"multiply_is_even"})
