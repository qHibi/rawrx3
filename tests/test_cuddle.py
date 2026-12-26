"""cuddle, the project manager."""
import shutil
import subprocess

import pytest

from rawrx3 import begging
from rawrx3.cuddle import main


@pytest.fixture
def pwoject(tmp_path, monkeypatch):
    assert main(["new", str(tmp_path / "app")]) == 0
    monkeypatch.chdir(tmp_path / "app")
    return tmp_path / "app"


def toy(folder, body="fn twice(x: i32) -> i32 { retuwn x plus x :3 }\n", manifest=None):
    (folder / "paws").mkdir(parents=True)
    (folder / "paws" / f"{folder.name}.rawr").write_text(body, encoding="utf-8")
    if manifest:
        (folder / "nya~.toml").write_text(manifest, encoding="utf-8")
    return folder


def use(pwoject, name="mathy"):
    (pwoject / "paws" / "main.rawr").write_text(
        f"impowt {name[0]}-{name}~ :3\nfn main() {{ pwint({name}.twice(21)) :3 }}\n", encoding="utf-8")


def git(folder, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=folder, check=True,
                   capture_output=True)


def test_new_check_build_run(pwoject, cxx, capfd):
    assert main([]) == 0
    assert main(["me"]) == 0
    assert "[love]" in capfd.readouterr().err
    assert main(["run"]) == 0
    assert "hewwo fwom youw nyew pwoject" in capfd.readouterr().out


def test_broken_pwoject(pwoject, capsys):
    (pwoject / "paws" / "main.rawr").write_text("x = nyope :3\n", encoding="utf-8")
    (pwoject / "paws" / "othew.rawr").write_text("y = 1\n", encoding="utf-8")
    assert main(["."]) == 1
    err = capsys.readouterr().err
    assert "nyope" in err and "missing ':3'" in err and "Don't touch me" in err
    assert main(["me"]) == 1
    assert "don't touch me" in capsys.readouterr().err


@pytest.mark.parametrize("damage, part", [
    (lambda p: (p / "nya~.toml").write_text("oops"), "can't wead"),
    (lambda p: (p / "nya~.toml").write_text('[pwoject]\nname = "color"'), "cowor"),
    (lambda p: (p / "paws").rename(p / "src"), "catgiwl"),
    (lambda p: shutil.rmtree(p / "paws"), "whewe awe"),
])
def test_complaints(pwoject, capsys, damage, part):
    damage(pwoject)
    assert main(["me"]) == 1
    assert part in capsys.readouterr().err.replace("\n", " ")


def test_folder_toy_with_its_own_toy(pwoject, cxx, capfd):
    toy(pwoject.parent / "helpew", "fn one() -> i32 { retuwn 1 :3 }\n")
    toy(pwoject.parent / "mathy", "impowt h-helpew~ :3\nfn twice(x: i32) -> i32 { retuwn x plus x :3 }\n",
        '[toys]\nhelpew = { path = "../helpew" }\n')
    assert main(["fetch", "../mathy"]) == 0
    use(pwoject)
    assert main(["run"]) == 0
    assert "42" in capfd.readouterr().out
    assert main(["take", "mathy"]) == 0
    assert "toys" not in (pwoject / "nya~.toml").read_text()


@pytest.mark.skipif(not shutil.which("git"), reason="needs git")
def test_git_toy_is_locked(pwoject, cxx, capfd):
    repo = toy(pwoject.parent / "mathy")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "one")
    assert main(["fetch", repo.as_uri()]) == 0
    use(pwoject)
    (repo / "paws" / "mathy.rawr").write_text("fn twice(x: i32) -> i32 { retuwn 0 :3 }\n", encoding="utf-8")
    git(repo, "commit", "-qam", "two")
    assert (pwoject / "fur" / "mathy").is_dir()
    shutil.rmtree(pwoject / "fur")  # fetched again, at the locked commit
    assert main(["run"]) == 0
    assert "42" in capfd.readouterr().out


def test_bad_gift_leaves_the_manifest_alone(pwoject):
    before = (pwoject / "nya~.toml").read_text()
    assert main(["fetch", "no-such-thing"]) == 1
    assert main(["fetch", (pwoject / "nothing.git").as_uri()]) == 1
    assert (pwoject / "nya~.toml").read_text() == before


def test_pwease_needs_begging_and_fixes_everything(pwoject, monkeypatch):
    for name in ("main.rawr", "othew.rawr"):
        (pwoject / "paws" / name).write_text("color = 1 :3\n", encoding="utf-8")
    monkeypatch.setattr("sys.stdin", iter(["no\n", "\n"]))
    assert main(["pwease"]) == 1
    monkeypatch.setattr(begging, "PHRASES", ("PWEASE",))
    monkeypatch.setattr("sys.stdin", iter(["PWEASE\n"]))
    assert main(["pwease"]) == 0
    assert main([]) == 0


def test_rude_cuddle_wont_check(pwoject, capsys):
    (pwoject / "paws" / "main.rawr").write_text('pwease "FUCK OFF"\npass;\n', encoding="utf-8")
    assert main([]) == 1
    assert "yourself" in capsys.readouterr().err
