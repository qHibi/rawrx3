"""pwease, imports, directives, rude mode, fix, state and the pet."""
import os

import pytest
from conftest import compile_error

from rawrx3 import begging, pet, state, swears
from rawrx3.cli import main
from rawrx3.compiler import compile_source
from rawrx3.errors import RawrError
from rawrx3.fixer import fix_source
from rawrx3.uwufy import add_sounds


def body(n, polite=()):
    lines = "".join(("pwease " if i in polite else "") + "pass :3\n" for i in range(1, n + 1))
    return "fn f() {\n" + lines + "}\n"


def put(tmp_path, source, name="a.rawr"):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    return str(path)


def errors(source, path=None, **kw):
    with pytest.raises(RawrError) as caught:
        compile_source(source, path, **kw)
    return [e.msg for e in caught.value.all()]


def test_pwease_is_due_on_every_sixth_or_seventh():
    assert len(errors(add_sounds(body(20)))) == 3  # 6, 13, 19
    compile_source(add_sounds(body(20, {6, 13, 19})))
    compile_source(add_sounds("x = 1 :3\n" * 12))  # globaws are exempt


@pytest.mark.parametrize("line", ["impowt n-nya.math~ as m :3", "import r-root.helpew~ as h :3",
                                  "impowt root.helpew as h :3"])
def test_import_forms(tmp_path, line):
    put(tmp_path, "", "root/helpew.rawr")
    if "math" not in line:
        compile_source(line, put(tmp_path, line))


def test_private_members(tmp_path):
    put(tmp_path, "pwivate fn hidden() { }\nfn shown() { }", "helpew.rawr")
    main_file = str(tmp_path / "a.rawr")
    compile_source("fwom helpew impowt shown :3\nshown() :3", main_file)
    assert "pwivate" in errors("fwom helpew impowt hidden :3", main_file)[0]
    assert "pwivate" in errors("impowt helpew as h :3\nh.hidden() :3", main_file)[0]


def test_unimported_builtins_get_a_hint():
    assert "fwom n-nya.gc~ impowt gc_live" in compile_error("pwint(gc_live()) :3")
    compile_source("impowt n-nya.gc~ as gc :3\npwint(gc.gc_live()) :3")


def test_includes(tmp_path, run):
    put(tmp_path, "fn thwee() -> i32 { retuwn 3 :3 }", "pawt.rawr")
    put(tmp_path, "static const int MAGIC = 7;\n", "extwa.hpp")
    source = 'pwease incwude "pawt.rawr"\npwease incwude "extwa.hpp"\npwint(thwee()) :3'
    path = put(tmp_path, source)
    assert "MAGIC = 7" in compile_source(source, path)
    assert run(source, path=path).stdout == "3\n"


@pytest.mark.parametrize("name, ok", [("my_pwogwam.rawr", True), ("my_program.rawr", False)])
def test_file_names(tmp_path, name, ok):
    path = put(tmp_path, "pass :3", name)
    if ok:
        compile_source("pass :3", path)
    else:
        assert "my_pwogwam.rawr" in errors("pass :3", path)[0]


@pytest.mark.parametrize("text, rude", [("in the grass", False), ("a grape", False), ("hello cocktail", False),
                                        ("you ass", True), ("Rape", True), ("unfuckingbelievable", True)])
def test_curses(text, rude):
    assert bool(swears.find(text)) is rude
    if rude:
        assert "CUWSE" in errors(f"// {text}\npass :3")[0]


def test_many_errors_and_diffs():
    source = "x = color :3\ny = 1 plus Twue :3\nz = nothing_hewe :3"
    with pytest.raises(RawrError) as caught:
        compile_source(source)
    assert len(caught.value.all()) >= 3
    text = caught.value.render(source, "a.rawr")
    assert "- x = color :3" in text and "+ x = cowor :3" in text


def test_a_bad_declaration_is_reported_once():
    assert len(errors("x = missing :3\npwint(x) :3\npwint(x) :3")) == 1


RUDE = 'pwease "FUCK OFF"\nfn color(value: i32) -> i32 { return value;\n}\nx: [i32; 2] = [0; 2];\n' \
       + "print(color(1));\n" * 9


def test_rude_mode_drops_the_rules():
    compile_source(RUDE)
    assert "';'" in errors('pwease "FUCK OFF"\nx = 1 :3')[0]


def test_fix_source():
    source = "fn color() {\n" + "    print(1) :3\n" * 14 + "}\n"
    compile_source(fix_source(source))


def test_fix_needs_begging_and_is_atomic(tmp_path, monkeypatch, capsys):
    path = put(tmp_path, "color = 1 :3\r\n")
    monkeypatch.setattr("sys.stdin", iter(["no\n", "\n"]))
    assert main(["fix", path]) == 1
    assert open(path, "rb").read() == b"color = 1 :3\r\n"
    monkeypatch.setattr(begging, "PHRASES", ("PWEASE",))
    monkeypatch.setattr("sys.stdin", iter(["PWEASE\n"]))
    assert main(["fix", path]) == 0
    assert open(path, "rb").read() == b"cowor = 1 :3\r\n"
    assert os.listdir(tmp_path) == ["a.rawr"]


@pytest.mark.parametrize("plea, moods", [
    ("PWEASE", {"smug"}),
    ("I am so very sorry for everything that I did to you", {"smug"}),
    ("I love you so much, will you please be mine forever", {"love", "flustered"}),
    ("sorry", {None}),
    ("you are the best and cutest compiler " * 5, {"smug"}),
])
def test_begging(plea, moods):
    assert begging.judge(plea, "PWEASE") in moods


def test_fuck_off_is_remembered(tmp_path, capsys, monkeypatch):
    path = put(tmp_path, "pass :3")
    assert main(["check", path]) == 0
    assert main(["check", path, "--fuck_off"]) == 1
    capsys.readouterr()
    assert main(["check", path]) == 1  # still remembers
    assert "yourself" in capsys.readouterr().err
    bad = put(tmp_path, "x = y;", "b.rawr")
    assert main(["emit", bad]) == 1
    err = capsys.readouterr().err
    assert "compile ewwow" in err and "vawiable" not in err and "[angry]" in err
    monkeypatch.setattr("sys.stdin", iter(["I am sorry, please forgive me, I was very very rude\n", "\n"]))
    assert main(["forgive"]) == 0
    assert state.load() is False


def test_directive_persists(tmp_path):
    assert main(["emit", put(tmp_path, 'pwease "FUCK OFF"\npass;'), "-o", str(tmp_path / "o.cpp")]) == 0
    assert state.load() is True


@pytest.mark.parametrize("damage, part", [
    (lambda f: f.write_text(f.read_text().replace("false", "true")), "stop tampering"),
    (lambda f: f.write_text(""), "no checksum"),
    (lambda f: f.unlink(), "doesnt exist"),
])
def test_tampering(tmp_path, capsys, damage, part):
    state.load()
    damage(state.status_file())
    assert main(["check", put(tmp_path, "pass :3")]) == 1
    assert part in capsys.readouterr().err


@pytest.mark.parametrize("mood", pet.MOODS)
def test_every_mood_draws(mood):
    for key in range(30):
        assert f"[{mood}]" in pet.draw(mood, str(key)).plain


@pytest.mark.parametrize("face, drawn", [
    ("^.^", " /\\_/\\\n( ^.^ )\n >   <"),
    ("˶˃⤙˂˶", " /\\_/\\\n(˶˃⤙˂˶)\n >   <"),
    (",,>﹏<,,", " /\\____/\\\n(,,>﹏<,,)\n >      <"),
])
def test_the_cat(face, drawn):
    assert pet.cat(face) == drawn
