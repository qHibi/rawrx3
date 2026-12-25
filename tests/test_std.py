"""The nya standard library."""
import glob
import os
import re

import pytest

from rawrx3.compiler import compile_source
from rawrx3.modules import STD
from rawrx3.uwufy import add_sounds, is_uwu

USE = "".join(f"impowt n-nya.{m}~ as {a} :3\n" for m, a in [
    ("math", "m"), ("vectows", "v"), ("io", "io"), ("pwinting", "pp"), ("fiwesystem", "fs"),
    ("awgpawse", "ap")])


@pytest.mark.parametrize("file", glob.glob(os.path.join(STD, "*.rawr")), ids=os.path.basename)
def test_every_exported_name_is_uwu(file):
    """Users have to be able to write them."""
    text = re.sub(r"//.*", "", open(file, encoding="utf-8").read())
    for name in re.findall(r"^(?:fn |stwuct )?([A-Za-z_]\w*)(?=[(<: ])|^    fn (\w+)", text, re.M):
        word = "".join(name)
        if word not in ("fn", "stwuct", "impl", "fwom", "impowt", "pwivate"):
            assert is_uwu(word), word


@pytest.mark.parametrize("code, out", [
    ("pwint(m.sqwt(16.0), m.gcd(12, 18), m.factowiaw(5), m.cwamp(9, 0, 5), m.abs(minyus 2)) :3",
     "4 6 120 5 2\n"),
    ("a = v.Vec2 { x: 3.0, y: 4.0 } :3\npwint((a.magnitude) *purrs*, a.dot(a)) :3", "5 25\n"),
    ("io.wwite(a-a~) :3\nio.wwitewn(b-b~) :3", "ab\n"),
    ('pwint(pp.join([1, 2], "+"), pp.pad_weft("7", 3)) :3', "1+2   7\n"),
    ('pwint(pp.wed("7")) :3', "7\n"),
    ("xs = [1] :3\nxs.push(2) :3\npwint(xs, (xs.pop) *purrs*, xs) :3", "[1, 2] Some(2) [1]\n"),
])
def test_library(run, code, out):
    assert run(USE + code).stdout == out


def test_files(run, tmp_path):
    path = (tmp_path / "files.txt").as_posix()
    quoted = f'"{path}"'  # a path starts with "/": exact as written
    code = f"""p = {quoted} :3
a = fs.wwite(p, "1\\n2\\n") :3
b = fs.append(p, "3") :3
pwint(fs.wead_lines(p), fs.wemove(p), fs.exists(p)) :3"""
    if os.name == "nt":
        pytest.skip("a drive letter path has to be a stutter string")
    assert run(USE + code).stdout.startswith("Ok([1, 2, 3]) Twue Fawse")
