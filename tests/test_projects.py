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


@pytest.mark.parametrize("depth, fen, leaves", [
    ("4", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "197281"),
    ("3", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "97862"),
    ("4", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "43238"),
    ("3", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", "9467"),
    ("3", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", "62379"),
])
def test_chess_move_generation(project, depth, fen, leaves):
    assert project("chess")("perft", depth, fen) == leaves + "\n"


def test_chess_finds_the_mate(project):
    assert "bestmove d1d8 scowe 99999" in project("chess")("seawch", "5", "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")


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


@pytest.mark.parametrize("depth, fen", [
    ("3", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"),
    ("3", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1"),
])
def test_chess_zobrist_keys_stay_in_step(project, depth, fen):
    assert project("chess")("hashcheck", depth, fen) == "0\n"
