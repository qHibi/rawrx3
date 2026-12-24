import argparse
import os
import shutil
import subprocess
import sys
import tempfile

from .compiler import compile_source
from .errors import RawrError


def find_cxx(explicit=None):
    for name in (explicit, os.environ.get("CXX"), "g++", "clang++", "c++"):
        if name and shutil.which(name):
            return shutil.which(name)
        if name and name == explicit:
            return None
    return None


def build_binary(cpp_code, output, cxx):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "out.cpp")
        with open(path, "w", encoding="utf-8") as f:
            f.write(cpp_code)
        return subprocess.run([cxx, "-std=gnu++17", "-O2", path, "-o", output],
                              capture_output=True, text=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="rawrx3", description="the rawrx3 compiwew :3")
    ap.add_argument("command", choices=["build", "run", "emit", "check"])
    ap.add_argument("file")
    ap.add_argument("-o", "--output", help="output path")
    ap.add_argument("--cxx", help="C++ compiler (default: $CXX, g++, clang++)")
    args = ap.parse_args(argv)

    try:
        with open(args.file, encoding="utf-8-sig") as f:
            source = f.read()
    except (OSError, UnicodeDecodeError) as e:
        print(f"uwu oh no: {e}", file=sys.stderr)
        return 1
    try:
        code = compile_source(source, args.file)
    except RawrError as e:
        print(e.render(source, args.file), file=sys.stderr)
        return 1

    if args.command == "check":
        print("wooks good :3")
        return 0
    if args.command == "emit":
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(code)
        else:
            sys.stdout.write(code)
        return 0

    cxx = find_cxx(args.cxx)
    if not cxx:
        print("uwu oh no: no C++ compiler found (need g++ or clang++)", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        stem = os.path.splitext(os.path.basename(args.file))[0]
        if args.command == "run":
            output = os.path.join(tmp, "program")
        else:
            output = args.output or stem + (".exe" if os.name == "nt" else "")
        if os.path.abspath(output) == os.path.abspath(args.file):
            print("uwu oh no: output would overwrite the source file", file=sys.stderr)
            return 1
        result = build_binary(code, output, cxx)
        if result.returncode:
            print("uwu oh no: the C++ compiler failed (this is a rawrx3 bug):\n" + result.stderr,
                  file=sys.stderr)
            return 1
        if args.command == "run":
            return subprocess.run([output]).returncode
    return 0
