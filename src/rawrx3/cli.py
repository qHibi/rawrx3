import argparse
import os
import shutil
import subprocess
import sys
import tempfile

from rich.syntax import Syntax
from rich.text import Text

from .compiler import compile_source
from .console import fail, stderr, stdout
from .errors import RawrError
from .uwufy import LEVELS, add_sounds, preprocess


def find_cxx(explicit=None):
    for name in (explicit, os.environ.get("CXX"), "g++", "clang++", "c++"):
        if name and shutil.which(name):
            return shutil.which(name)
        if name and name == explicit:
            return None
    return None


def build_binary(cpp_code, output, cxx, color=False):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "out.cpp")
        with open(path, "w", encoding="utf-8") as f:
            f.write(cpp_code)
        flags = ["-fdiagnostics-color=always"] if color else []
        return subprocess.run([cxx, "-std=gnu++17", "-O2", *flags, path, "-o", output],
                              capture_output=True, text=True)


def show(code, output, language):
    """Write generated code to a file, or to stdout (highlighted on a terminal only,
    so that redirected output stays valid code)."""
    if output:
        with open(output, "w", encoding="utf-8", newline="\n") as f:
            f.write(code)
        stdout().print(Text.assemble(("wrote ", "bold green"), (output, "bold cyan")))
        return 0
    console = stdout()
    if console.is_terminal and not console.no_color:
        console.print(Syntax(code, language, background_color="default", word_wrap=True))
    else:
        sys.stdout.write(code)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="rawrx3", description="the rawrx3 compilew :3")
    ap.add_argument("command", choices=["build", "run", "emit", "check", "uwufy", "nya"])
    ap.add_argument("file")
    ap.add_argument("-o", "--output", help="output path")
    ap.add_argument("--cxx", help="C++ compiler (default: $CXX, g++, clang++)")
    ap.add_argument("--level", choices=list(LEVELS), default="uwu",
                    help="how silly strings get (names never change)")
    args = ap.parse_args(argv)

    try:
        with open(args.file, encoding="utf-8-sig") as f:
            source = f.read()
    except (OSError, UnicodeDecodeError) as e:
        return fail(e)
    if args.command == "uwufy":
        return show(preprocess(source), args.output, "rust")
    if args.command == "nya":
        return show(add_sounds(source), args.output, "rust")
    try:
        code = compile_source(source, args.file, LEVELS[args.level])
    except RawrError as e:
        stderr().print(e.rich(source, args.file))
        return 1

    if args.command == "check":
        stdout().print(Text("looks good :3", "bold green"))
        return 0
    if args.command == "emit":
        return show(code, args.output, "cpp")

    cxx = find_cxx(args.cxx)
    if not cxx:
        return fail("no C++ compiler found (need g++ or clang++)")
    with tempfile.TemporaryDirectory() as tmp:
        stem = os.path.splitext(os.path.basename(args.file))[0]
        if args.command == "run":
            output = os.path.join(tmp, "program")
        else:
            output = args.output or stem + (".exe" if os.name == "nt" else "")
        if os.path.abspath(output) == os.path.abspath(args.file):
            return fail("output would overwrite the source file")
        result = build_binary(code, output, cxx, color=stderr().is_terminal)
        if result.returncode:
            fail("the C++ compiler failed (this is a rawrx3 bug):")
            stderr().print(Text.from_ansi(result.stderr))
            return 1
        if args.command == "run":
            return subprocess.run([output]).returncode
    stdout().print(Text.assemble(("built ", "bold green"), (output, "bold cyan")))
    return 0
