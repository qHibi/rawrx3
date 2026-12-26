"""The example pwojects, built and run the way a person would."""
import shutil
import subprocess
from pathlib import Path

import pytest

from rawrx3.cli import build_binary
from rawrx3.compiler import compile_source

PROJECTS = Path(__file__).parent.parent / "examples" / "pwojects"


@pytest.fixture
def project(tmp_path, cxx):
    def start(name):
        folder = tmp_path / name
        shutil.copytree(PROJECTS / name, folder)
        main = folder / "main.rawr"
        binary = str(folder / "program")
        built = build_binary(compile_source(main.read_text(encoding="utf-8"), str(main)), binary, cxx)
        assert built.returncode == 0, built.stderr

        def run(*args, stdin=""):
            done = subprocess.run([binary, *args], input=stdin, cwd=folder, capture_output=True,
                                  text=True, timeout=30)
            assert done.returncode == 0, done.stderr
            return done.stdout
        return run
    return start


def test_todo(project):
    run = project("todo")
    run("add", "milk", "fish")
    out = run("done", "1", "9")
    assert "nyo task 9" in out and "[x]   fish" in out


def test_bank(project):
    out = project("bank")()
    assert "moved 100, 400 left" in out and "{Mimi: 400, Bobo: 120}" in out


def test_cawc(project):
    out = project("cawc")(stdin="1+2*3\n1/0\n-2*(3+4)\n")
    assert "7" in out and "divided by zewo" in out and "-14" in out


def test_wowdcount(project):
    assert project("wowdcount")("sample.txt", "-n", "1").split() == ["the", "4"]


def test_pawticles(project):
    assert "@ Vec2 { x: 2, y: 1 }" in project("pawticles")()


def test_dungeon(project):
    assert "bag: [fish]" in project("dungeon")(stdin="north\ntake\nquit\n")


@pytest.mark.parametrize("program", ["hewwo.bf"])
def test_bwainfwick(project, program):
    assert project("bwainfwick")(program) == "Hello World!\n"


def test_string_functions(run):
    source = """fwom n-nya.stwings~ impowt split, contains, twim, pawse_int, ends_with :3
pwint(split(a-a,b~, ","), contains(a-abc~, b-b~), twim("  x  "), pawse_int("42"), ends_with(a-abc~, b-bc~)) :3"""
    from rawrx3.fixer import fix_source
    assert run(fix_source(source)).stdout == "[a, b] Twue x Some(42) Twue\n"


def test_the_minyus_hint_keeps_the_nyumber_apawt():
    from rawrx3.errors import RawrError
    with pytest.raises(RawrError) as caught:
        compile_source("x = -2.0 :3")
    assert "+ x = minyus 2.0 :3" in caught.value.render("x = -2.0 :3", "a.rawr")
