import subprocess
from pathlib import Path

import pytest

from rawrx3.cli import main

ROOT = Path(__file__).parent.parent


def write(tmp_path, source, name="a.rawr"):
    path = tmp_path / name
    path.write_text(source, encoding="utf-8")
    return str(path)


def test_check(tmp_path, capsys):
    assert main(["check", write(tmp_path, "pwint(1) :3")]) == 0
    assert capsys.readouterr().out == "looks good :3\n"


def test_errors_go_to_stderr(tmp_path, capsys):
    assert main(["check", write(tmp_path, "x = [1, color] :3")]) == 1
    out, err = capsys.readouterr()
    assert out == "" and "uwu oh no:" in err and "use 'colow'" in err and "[1, color]" in err


@pytest.mark.parametrize("argv", [
    ["check", "{good}"], ["check", "{bad}"], ["emit", "{good}"], ["uwufy", "{good}"],
    ["check", "{missing}"],
])
def test_everything_is_colored_when_forced(tmp_path, capsys, monkeypatch, argv):
    monkeypatch.setenv("FORCE_COLOR", "1")
    files = {"good": write(tmp_path, "pwint(1) :3"), "bad": write(tmp_path, "x = y :3", "b.rawr"),
             "missing": str(tmp_path / "no.rawr")}
    main([a.format(**files) for a in argv])
    out, err = capsys.readouterr()
    assert "\033[" in out + err


def test_emit_is_plain_cpp_when_piped(tmp_path, capsys):
    assert main(["emit", write(tmp_path, "pwint(1) :3")]) == 0
    out = capsys.readouterr().out
    assert "int main()" in out and "\033" not in out


def test_emit_to_file(tmp_path, capsys):
    target = tmp_path / "out.cpp"
    assert main(["emit", write(tmp_path, "pwint(1) :3"), "-o", str(target)]) == 0
    assert "int main()" in target.read_text(encoding="utf-8")
    assert "wrote" in capsys.readouterr().out


def test_uwufy_output_compiles(tmp_path):
    plain = 'fn color(value: i32) -> i32 { return value plus 1 :3 }\n' + "print(color(1)) :3\n" * 8
    target = tmp_path / "out.rawr"
    assert main(["uwufy", write(tmp_path, plain), "-o", str(target)]) == 0
    text = target.read_text(encoding="utf-8")
    assert "retuwn" in text and "-" in text.replace("->", "")
    assert main(["check", str(target)]) == 0


def test_build(tmp_path, cxx, capsys):
    target = tmp_path / "prog"
    assert main(["build", write(tmp_path, "pwint(1) :3"), "-o", str(target), "--cxx", cxx]) == 0
    assert "built" in capsys.readouterr().out
    assert subprocess.run([str(target)], capture_output=True).returncode == 0


def test_missing_compiler(tmp_path, capsys):
    assert main(["run", write(tmp_path, "pwint(1) :3"), "--cxx", "no-such-compiler"]) == 1
    assert "no C++ compiler" in capsys.readouterr().err


def test_output_may_not_overwrite_source(tmp_path, cxx, capsys):
    source = write(tmp_path, "pwint(1) :3")
    assert main(["build", source, "-o", source]) == 1
    assert "overwrite" in capsys.readouterr().err


@pytest.mark.parametrize("example", sorted((ROOT / "examples").glob("*.rawr")), ids=lambda p: p.name)
def test_examples_compile(example):
    assert main(["check", str(example)]) == 0


def test_imports(tmp_path, run):
    write(tmp_path, "fn doubwe(x: i32) -> i32 { retuwn x muwtiply 2 :3 }", "helpew.rawr")
    main_file = write(tmp_path, "impowt helpew as h :3\nfwom helpew impowt doubwe :3\n"
                                "pwint(h.doubwe(1), doubwe(2)) :3")
    source = Path(main_file).read_text(encoding="utf-8")
    assert run(source, path=main_file).stdout == "2 4\n"
