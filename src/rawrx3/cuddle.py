"""cuddle, the rawrx3 pwoject manyagew.

A pwoject is a folder with nya~.toml, shaped like a catgiwl: souwces in paws/,
what gets built in tail/, fetched toys in fur/. Dependencies ("toys") are folders or git repos; nya~.lock remembers
the exact commit of each git one.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from rich.text import Text

from . import begging, heart, highlight, pet, state
from .cheader import INCLUDE, included_names
from .cli import GO_AWAY, build_binary, find_cxx
from .cli import run_program
from .compiler import compile_source
from .console import stderr, stdout
from .errors import RawrError
from .fixer import fix_source, write_atomically
from .modules import RUDE_DIRECTIVE
from .uwufy import is_uwu, uwufy_identifier

MANIFEST, LOCK, SOURCES, BUILD, TOYS = "nya~.toml", "nya~.lock", "paws", "tail", "fur"
COMMANDS = ("new", "me", "run", "fetch", "take", "pwease", "gift", "headpat")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
REVISION = re.compile(r"[A-Za-z0-9._/][A-Za-z0-9._/-]*")


class Problem(Exception):
    """Something is wrong with the pwoject."""


def say(mood, key, line):
    stderr().print(pet.draw(mood, key, line))


def note(word, detail=""):
    stderr().print(Text.assemble((f"{word} ", "bold green"), (detail, "bold cyan")))


def uwu_name(text):
    """A dependency or pwoject name that rawrx3 code can spell."""
    words = re.sub(r"\W+", "_", text).strip("_") or "toy"
    if words[0].isdigit():
        words = "toy_" + words
    return words if is_uwu(words) else uwufy_identifier(words)


def read_toml(path):
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        raise Problem(f"thewe is nyo {path.name} in {path.parent}. 'cuddle new <nyame>' makes a pwoject") from None
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise Problem(f"I can't wead {path}: {e}") from None


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve()
        data = read_toml(self.root / MANIFEST)
        info, self.toys = data.get("pwoject"), data.get("toys", {})
        if not isinstance(info, dict) or not isinstance(info.get("name"), str):
            raise Problem(f"{MANIFEST} needs a [pwoject] table with a name")
        self.name = info["name"]
        if not NAME.fullmatch(self.name) or not is_uwu(self.name):
            raise Problem(f"'{self.name}' is nyot an uwu pwoject nyame, call it '{uwu_name(self.name)}'")
        if not isinstance(self.toys, dict):
            raise Problem("[toys] has to be a table")
        for wrong, right in (("src", SOURCES), ("build", BUILD)):
            if (self.root / wrong).is_dir() and not (self.root / right).is_dir():
                raise Problem(f"what is '{wrong}/'?! a catgiwl keeps that in '{right}/'")
        self.sources = self.root / SOURCES
        if not self.sources.is_dir():
            raise Problem(f"whewe awe the {SOURCES}/? youw souwces go thewe")
        main = info.get("main", f"{SOURCES}/main.rawr")
        self.main = (self.root / str(main)).resolve()
        if not self.main.is_relative_to(self.root):
            raise Problem("main has to be inside the pwoject")

    @classmethod
    def find(cls, start="."):
        folder = Path(start).resolve()
        for candidate in (folder, *folder.parents):
            if (candidate / MANIFEST).is_file():
                return cls(candidate)
        raise Problem(f"thewe is nyo {MANIFEST} hewe ow above. 'cuddle new <nyame>' makes a pwoject")


# ---------------------------------------------------------------- toys

def git(*args, cwd):
    if not shutil.which("git"):
        raise Problem("I need git to fetch that")
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if done.returncode:
        reason = done.stderr.strip().splitlines()
        raise Problem(f"git {args[0]} faiwed: {reason[-1] if reason else 'no idea why'}")
    return done.stdout.strip()


def fetch(project, name, spec, owner, locked):
    """Clone a git toy into fur/ and check out the wanted commit."""
    url, rev = spec["git"], spec.get("rev")
    if not isinstance(url, str) or url.startswith("-"):
        raise Problem(f"toy '{name}' has a stwange git addwess")
    if rev is not None and not (isinstance(rev, str) and REVISION.fullmatch(rev)):
        raise Problem(f"toy '{name}' has a stwange rev")
    commit = None
    if locked.get("git") == url and locked.get("rev") == rev:
        commit = locked.get("commit")
        if commit is not None and not REVISION.fullmatch(str(commit)):
            raise Problem(f"{LOCK} is bwoken, dewete it")
    box = project.root / TOYS
    target = box / name
    if commit and (target / ".git").is_dir() and git("rev-parse", "HEAD", cwd=target) == commit \
            and git("config", "remote.origin.url", cwd=target) == url:
        return target, commit
    if target.exists():
        shutil.rmtree(target)
    box.mkdir(parents=True, exist_ok=True)
    note("fetching", f"{name} ({url})")
    # a relative address is relative to whoever asked for it
    local = owner / url
    git("clone", "--quiet", "--", str(local.resolve()) if "://" not in url and local.is_dir() else url,
        str(target), cwd=owner)
    git("config", "remote.origin.url", url, cwd=target)
    if commit or rev:
        git("checkout", "--quiet", commit or rev, "--", cwd=target)
    return target, git("rev-parse", "HEAD", cwd=target)


def resolve(project):
    """Fetches every toy, and theiw toys. Returns name -> souwce folder."""
    lock_file = project.root / LOCK
    locked = read_toml(lock_file).get("toys", {}) if lock_file.exists() else {}
    packages, sources, commits = {}, {}, {}
    queue = [(name, spec, project.root, None) for name, spec in project.toys.items()]
    while queue:
        name, spec, owner, fence = queue.pop(0)
        if not NAME.fullmatch(name) or not is_uwu(name) or name == "nya":
            raise Problem(f"'{name}' is nyot a good toy nyame, twy '{uwu_name(name)}'")
        if not isinstance(spec, dict) or ("git" in spec) == ("path" in spec):
            raise Problem(f"toy '{name}' needs eithew git = \"...\" ow path = \"...\"")
        if "path" in spec:
            folder = (owner / str(spec["path"])).resolve()
            if fence and not folder.is_relative_to(fence):
                raise Problem(f"toy '{name}' points outside of the git wepo that wants it")
            source = ("path", str(folder))
        else:
            source = ("git", spec["git"], spec.get("rev"))
        if name in sources:
            if sources[name] != source:
                raise Problem(f"two diffewent toys awe both called '{name}'")
            continue
        sources[name] = source
        if "git" in spec:
            folder, commit = fetch(project, name, spec, owner, locked.get(name, {}))
            commits[name] = {"git": spec["git"], "rev": spec.get("rev"), "commit": commit}
            fence = folder.resolve()
        if not folder.is_dir():
            raise Problem(f"toy '{name}' is missing: {folder}")
        packages[name] = str(folder / SOURCES if (folder / SOURCES).is_dir() else folder)
        if (project.sources / f"{name}.rawr").exists():
            raise Problem(f"'{name}' is both a toy and {SOURCES}/{name}.rawr, wename one")
        if (folder / MANIFEST).is_file():
            for child, child_spec in read_toml(folder / MANIFEST).get("toys", {}).items():
                queue.append((child, child_spec, folder, fence))
    write_lock(lock_file, commits)
    return packages


def write_lock(path, commits):
    out = ["# made by cuddle, nyo touchy"]
    for name in sorted(commits):
        out.append(f"\n[toys.{name}]")
        out += [f"{key} = {json.dumps(value)}" for key, value in commits[name].items() if value is not None]
    text = "\n".join(out) + "\n"
    if commits:
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    else:
        path.unlink(missing_ok=True)


def write_toys(project, toys):
    """Rewrite only the [toys] part of nya~.toml."""
    path = project.root / MANIFEST
    kept, inside = [], False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("["):
            inside = bool(re.match(r"\s*\[\s*toys\s*[\].]", line))
        if not inside:
            kept.append(line)
    out = "\n".join(kept).rstrip() + "\n"
    if toys:
        out += "\n[toys]\n" + "".join(
            f"{name} = {{ {', '.join(f'{k} = {json.dumps(v)}' for k, v in spec.items())} }}\n"
            for name, spec in toys.items())
    write_atomically(path, out)


# ---------------------------------------------------------------- commands

def source_files(path):
    """The .rawr files to look at: a pwoject's paws, a folder, or one file."""
    path = Path(path)
    if path.is_file():
        return [path], None
    if not path.is_dir():
        raise Problem(f"'{path}' does nyot exist")
    project = Project(path) if (path / MANIFEST).is_file() else None
    top = project.sources if project else path
    files = sorted(f for f in top.rglob("*.rawr")
                   if not {BUILD, TOYS, ".git", ".venv"} & set(f.relative_to(top).parts))
    if not files:
        raise Problem(f"thewe awe nyo .rawr files in {top}")
    return files, project


def read(path):
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Problem(f"I can't wead {path}: {e}") from None


def shown(path):
    return os.path.relpath(path)


def compile_one(path, rude, packages):
    """C++ for `path`, or None after complaining."""
    text = read(path).replace("\r\n", "\n")
    try:
        return compile_source(text, str(path), 2, rude, packages)
    except RawrError as e:
        if rude:
            stderr().print(f"{shown(path)}: theres a compile ewwow.", markup=False)
        else:
            stderr().print(e.rich(text, shown(path), highlight.line))
        return None


def check(path, rude):
    if rude:
        say("angry", "check", GO_AWAY[0])
        return 1
    files, project = source_files(path)
    top = project.root if project else Path(path) if Path(path).is_dir() else Path(path).parent
    visit = heart.Visit(stderr(), top, recursive=project is not None)
    if not visit.awake():
        return 1
    visit.greet()
    packages = resolve(project) if project else {}
    included = set()  # files that awe pasted into anothew awe checked thewe
    for file in files:
        for name in INCLUDE.findall(read(file)):
            other = (file.parent / name).resolve()
            if other != file.resolve():
                included.add(other)
    checked = [f for f in files if f.resolve() not in included]
    broken = [f for f in checked if compile_one(f, rude, packages) is None]
    if broken:
        visit.done(False, "angry", str(len(broken)), f"{len(broken)} of youw {len(checked)} files awe bwoken. "
                   "Don't touch me until you fix them!")
        return 1
    note("checked", f"{len(checked)} file(s), all good :3")
    visit.done(True, "happy", "check", "Hmph. Nyothing wwong... this time.")
    return 0


def build(rude, cxx_name=None):
    """Returns the built binary, or None."""
    project = Project.find()
    if not project.main.is_file():
        raise Problem(f"thewe is nyo {shown(project.main)} to build")
    visit = heart.Visit(stderr(), project.root, recursive=True)
    if not visit.awake():
        return None
    visit.greet()
    packages = resolve(project)
    code = compile_one(project.main, rude, packages)
    if code is None:
        if rude:
            say("angry", project.name, "Don't touch me!")
        else:
            visit.done(False, "angry", project.name, "D-don't touch me!! It doesn't even compile!")
        return None
    cxx = find_cxx(cxx_name)
    if not cxx:
        raise Problem("nyo C++ compiler found (need g++ or clang++)")
    tail = project.root / BUILD
    tail.mkdir(exist_ok=True)
    output = str(tail / (project.name + (".exe" if os.name == "nt" else "")))
    result = build_binary(code, output, cxx, color=stderr().is_terminal, include_dir=str(project.main.parent))
    if result.returncode:
        stderr().print(Text.from_ansi(result.stderr))
        visit.done(False, "angry", project.name, "D-don't touch me!! The C++ compiler hated it!")
        return None
    note("built", shown(output))
    if rude:
        say("angry", project.name, "It built. Whatever.")
    else:
        visit.done(True, "love", project.name, "I-I guess it's alright... b-but only because it was you. ♡")
    return output


def gift(present, rude):
    if rude:
        say("angry", "gift", "Keep youw pwesents. You know what you said.")
        return 1
    if present not in heart.PRESENTS:
        if os.path.exists(present) or "://" in present or present.endswith(".git"):
            raise Problem(f"gift is fow pwesents nyow, dependencies are 'cuddle fetch {present}'")
        raise Problem(f"what is '{present}'? I like: {', '.join(heart.PRESENTS)}")
    mood, line = heart.give(present)
    say(mood, present, line)
    return 0


def headpat(rude):
    if rude:
        say("angry", "headpat", "Don't touch me.")
        return 1
    mood, line = heart.headpat()
    say(mood, "headpat", line)
    return 0


def fetch_toy(toy, name, rev, force_git):
    project = Project.find()
    is_folder = os.path.isdir(toy) and not force_git
    if is_folder:
        if rev:
            raise Problem("a folder has nyo revisions")
        spec = {"path": Path(os.path.relpath(Path(toy).resolve(), project.root)).as_posix()}
    else:
        if not (force_git or "://" in toy or toy.startswith("git@") or toy.endswith(".git")):
            raise Problem(f"'{toy}' is nyot a folder ow a git addwess. Thewe is nyo toy shop, "
                          "only git wepos and folders")
        url = Path(toy).resolve().as_posix() if os.path.isdir(toy) else toy
        spec = {"git": url, **({"rev": rev} if rev else {})}
    base = re.split(r"[/\\:]", str(Path(toy).resolve()) if is_folder else toy.rstrip("/"))[-1]
    name = name or uwu_name(base.removesuffix(".git"))
    if name in project.toys:
        raise Problem(f"you alweady gave me '{name}'. 'cuddle take {name}' first")
    before = (project.root / MANIFEST).read_text(encoding="utf-8")
    project.toys = {**project.toys, name: spec}
    write_toys(project, project.toys)
    try:
        resolve(project)
    except BaseException:
        write_atomically(project.root / MANIFEST, before)
        raise
    note("fetched", name)
    stderr().print(f"use it with: impowt {name[0]}-{name}~ :3", markup=False)
    say("flustered", name, "F-for me?! It's not like I wanted it...")
    return 0


def take(name):
    project = Project.find()
    if name not in project.toys:
        raise Problem(f"you nyevew gave me '{name}'")
    del project.toys[name]
    write_toys(project, project.toys)
    resolve(project)
    shutil.rmtree(project.root / TOYS / name, ignore_errors=True)
    note("took back", name)
    say("sad", name, "Y-you're taking it back...?")
    return 0


def pwease():
    project = Project.find()
    files, _ = source_files(project.root)
    if not begging.beg(stderr(), project.name):
        return 1
    changed = 0
    for file in files:
        source = read(file)
        text = source.replace("\r\n", "\n")
        fixed = fix_source(text, included_names(text, str(file.parent)))
        if "\r\n" in source:
            fixed = fixed.replace("\n", "\r\n")
        if fixed != source:
            write_atomically(file, fixed)
            note("fixed", shown(file))
            changed += 1
    note("done", f"{changed} of {len(files)} file(s) needed fixing")
    return 0


def new(folder):
    root = Path(folder)
    name = root.resolve().name
    if not NAME.fullmatch(name) or not is_uwu(name):
        raise Problem(f"'{name}' is nyot an uwu pwoject nyame, call it '{uwu_name(name)}'")
    if (root / MANIFEST).exists() or (root / SOURCES / "main.rawr").exists():
        raise Problem(f"'{folder}' alweady has a pwoject in it")
    (root / SOURCES).mkdir(parents=True, exist_ok=True)
    (root / MANIFEST).write_text(f'[pwoject]\nname = "{name}"\nversion = "0.1.0"\n'
                                 f'main = "{SOURCES}/main.rawr"\n', encoding="utf-8")
    (root / SOURCES / "main.rawr").write_text(
        fix_source("fn main() {\n    pwint(h-hewwo fwom youw nyew pwoject~) :3\n}\n"), encoding="utf-8")
    if not (root / ".gitignore").exists():
        (root / ".gitignore").write_text(f"{BUILD}/\n{TOYS}/\n", encoding="utf-8")
    note("made", str(root))
    say("happy", name, "A new pwoject? ...I'll help. Just this once.")
    return 0


def parse(argv):
    """`cuddle [path]` checks; `cuddle <command> ...` does something else."""
    if not argv or argv[0] not in COMMANDS and argv[0] not in ("-h", "--help"):
        ap = argparse.ArgumentParser(prog="cuddle")
        ap.add_argument("path", nargs="?", default=".")
        args = ap.parse_args(argv)
        args.command = "check"
        return args
    ap = argparse.ArgumentParser(
        prog="cuddle", description="the rawrx3 pwoject manyagew :3",
        epilog="`cuddle [path]` checks evewy souwce file in path (default: the cuwwent folder)")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("new", help="make a pwoject").add_argument("path")
    for command, text in (("me", "fetch toys and build"), ("run", "build and run (args aftew --)")):
        sub.add_parser(command, help=text).add_argument("--cxx", help="C++ compiler")
    sub.add_parser("gift", help="give her a pwesent: " + ", ".join(heart.PRESENTS)).add_argument("present")
    sub.add_parser("headpat", help="she earned it (ow you did)")
    give = sub.add_parser("fetch", help="add a git wepo or folder as a dependency")
    give.add_argument("toy")
    give.add_argument("--name", help="what youw code calls it")
    give.add_argument("--rev", help="git tag, bwanch or commit")
    give.add_argument("--git", action="store_true", help="tweat a folder as a git wepo")
    sub.add_parser("take", help="wemove a dependency").add_argument("name")
    sub.add_parser("pwease", help="beg, then fix evewy souwce file")
    return ap.parse_args(argv)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    extra = []
    if "--" in argv:
        argv, extra = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    args = parse(argv)
    try:
        rude = state.load()
        # a diwective in any of the pwoject's files counts, like with rawrx3 itself
        if args.command in ("check", "me", "run") and not rude:
            start = Path(args.path if args.command == "check" else ".")
            files = [start] if start.is_file() else list((start / SOURCES).rglob("*.rawr"))
            if any(RUDE_DIRECTIVE.search(read(f)) for f in files):
                state.save(True)
                rude = True
        match args.command:
            case "check":
                return check(args.path, rude)
            case "me":
                return 0 if build(rude, args.cxx) else 1
            case "run":
                binary = build(rude, args.cxx)
                stdout().file.flush()
                return run_program([binary, *extra]) if binary else 1
            case "fetch":
                return fetch_toy(args.toy, args.name, args.rev, args.git)
            case "gift":
                return gift(args.present, rude)
            case "headpat":
                return headpat(rude)
            case "take":
                return take(args.name)
            case "pwease":
                return pwease()
            case "new":
                return new(args.path)
    except state.StateError as e:
        stderr().print(str(e), style="bold red", markup=False)
    except Problem as e:
        say("angry", str(e), "What did you DO to this pwoject?!" )
        stderr().print(str(e), style="bold yellow", markup=False)
    except OSError as e:
        stderr().print(f"cuddle: {e}", style="bold red", markup=False)
    return 1


if __name__ == "__main__":
    sys.exit(main())
