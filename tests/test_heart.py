"""Nap time, gwudges, jealousy, missing you and headpats."""
import pytest

from rawrx3 import begging, state
from rawrx3.cli import main as rawrx3
from rawrx3.cuddle import main as cuddle


@pytest.fixture
def program(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    file = tmp_path / "main.rawr"
    file.write_text("x = 1 :3\n", encoding="utf-8")
    return file


def check(capsys, expected=0):
    assert rawrx3(["check", "main.rawr"]) == expected
    return " ".join(capsys.readouterr().err.split())


def test_nap_time_needs_a_present(program, capsys, monkeypatch):
    monkeypatch.setenv("RAWRX3_CLOCK", "2026-06-02T03:00:00")
    assert "Go to bed" in check(capsys, 1)
    assert cuddle(["gift", "chocowate"]) == 0
    check(capsys)
    monkeypatch.setenv("RAWRX3_CLOCK", "2026-06-03T02:30:00")  # the next night
    assert "Go to bed" in check(capsys, 1)


def test_presents_she_does_not_know(program, capsys):
    assert cuddle(["gift", "rock"]) == 1
    assert "chocowate" in capsys.readouterr().err
    assert cuddle(["gift", "https://x/toy.git"]) == 1
    assert "cuddle fetch" in capsys.readouterr().err


def test_gwudge_outlasts_the_apology(program, capsys, monkeypatch):
    state.load()
    state.save(True)
    monkeypatch.setattr(begging, "PHRASES", ("PWEASE",))
    monkeypatch.setattr("sys.stdin", iter(["PWEASE\n"]))
    assert rawrx3(["forgive"]) == 0
    capsys.readouterr()
    assert [("[cold]" in check(capsys)) for _ in range(6)] == [True] * 5 + [False]
    state.save(True)
    state.save(False)
    assert state.read()["grudge"] == 10


@pytest.mark.parametrize("name", ["othew.py", "vec.hpp", "lib.rs"])
def test_jealousy(program, capsys, name):
    (program.parent / name).write_text("", encoding="utf-8")
    assert "[jealous]" in check(capsys)


def test_she_missed_you(program, capsys, monkeypatch):
    assert "days" not in check(capsys)
    monkeypatch.setenv("RAWRX3_CLOCK", "2026-06-11T12:00:00")
    assert "10 days" in check(capsys)
    assert "days" not in check(capsys)


def test_headpats(program, capsys):
    program.write_text("x = nyope :3\n", encoding="utf-8")
    for _ in range(5):
        check(capsys, 1)
    program.write_text("x = 1 :3\n", encoding="utf-8")
    assert "headpat" in check(capsys)
    assert "headpat" in check(capsys)
    assert cuddle(["headpat"]) == 0
    assert "pwoud" in capsys.readouterr().err
    assert "headpat" not in check(capsys)
