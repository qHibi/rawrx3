import argparse
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile

from rich.text import Text

from . import begging, heart, highlight, pet, state
from .cheader import included_names
from .compiler import compile_source
from .console import fail, stderr, stdout
from .errors import RawrError
from .fixer import fix_source, write_atomically
from .modules import RUDE_DIRECTIVE
from .uwufy import LEVELS, preprocess

def run_program(command):
    """Run a built program. Ctrl+C is the program's to deal with: we only wait."""
    # a Python handler (unlike SIG_IGN) is back to the default in the child
    before = signal.signal(signal.SIGINT, lambda *_: None)
    try:
        code = subprocess.run(command).returncode
    finally:
        signal.signal(signal.SIGINT, before)
    return 128 - code if code < 0 else code


GO_AWAY = ("Hmph, Go do it yourself b-baka!!!", "Hmph! Check it yourself, b-baka!!!",
           "W-why would I check anything for YOU?! Go do it yourself, baka!",
           "Hmph. Do it yourself. You know what you said.")


def find_cxx(explicit=None):
    for name in (explicit, os.environ.get("CXX"), "g++", "clang++", "c++"):
        if name and shutil.which(name):
            return shutil.which(name)
        if name and name == explicit:
            return None
    return None


def build_binary(cpp_code, output, cxx, color=False, include_dir=None):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "out.cpp")
        with open(path, "w", encoding="utf-8") as f:
            f.write(cpp_code)
        flags = ["-fdiagnostics-color=always"] if color else []
        if include_dir:
            flags += ["-iquote", include_dir]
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
        console.print(highlight.syntax(code, language))
    else:
        sys.stdout.write(code)
    return 0


def parser():
    ap = argparse.ArgumentParser(prog="rawrx3", description="the rawrx3 compilew :3")
    ap.add_argument("command", choices=["build", "run", "emit", "check", "uwufy", "fix",
                                        "forgive", "pet"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("-o", "--output", help="output path")
    ap.add_argument("--cxx", help="C++ compiler (default: $CXX, g++, clang++)")
    ap.add_argument("--level", choices=list(LEVELS), default="uwu",
                    help="how silly strings get (names never change)")
    ap.add_argument("--fuck_off", "--fuck-off", action="store_true",
                    help="turn the cute rules off. The compiler will remember this.")
    return ap


def play():
    """`rawrx3 pet`: keep it company."""
    console = stdout()
    console.print(pet.draw("hmph", "hello"))
    console.print(f"Commands: {', '.join(pet.ACTIONS)}, quit", markup=False)
    for count, line in enumerate(sys.stdin):
        action = line.strip().lower()
        if action == "quit":
            break
        if action in pet.ACTIONS:
            moods = pet.ACTIONS[action]
            console.print(pet.draw(random.choice(moods), f"{action}{count}"))
        else:
            console.print("Huh? Speak properly, dummy.", style="magenta")
    console.print(pet.draw("sad", "bye"))
    return 0


def main(argv=None):
    ap = parser()
    argv = sys.argv[1:] if argv is None else list(argv)
    extra = []
    if "--" in argv:  # everything after it belongs to your program
        argv, extra = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    args = ap.parse_args(argv)
    try:
        rude = state.load()
        if args.fuck_off and not rude:
            state.save(True)
            rude = True
            stderr().print(pet.draw("angry", "rude", "F-FINE! Be like that!"))
    except state.StateError as e:
        stderr().print(str(e), style="bold red", markup=False)
        return 1

    if args.command == "pet":
        if rude:
            stderr().print(pet.draw("angry", "pet", "Don't touch me."))
            return 1
        return play()
    if args.command == "forgive":
        if not rude:
            stdout().print(pet.draw("hmph", "forgive", "Forgive you for what? Did you do something?"))
            return 0
        if not begging.beg(stderr(), "forgive"):
            return 1
        state.save(False)
        return 0
    if not args.file:
        ap.error(f"'{args.command}' needs a file")

    try:
        with open(args.file, encoding="utf-8-sig", newline="") as f:
            source = f.read()
    except (OSError, UnicodeDecodeError) as e:
        return fail(e)
    if not rude and RUDE_DIRECTIVE.search(source):
        state.save(True)
        rude = True
    text = source.replace("\r\n", "\n")

    if args.command == "uwufy":
        return show(preprocess(text), args.output, "rawrx3")
    if args.command == "fix":
        if not begging.beg(stderr(), os.path.basename(args.file)):
            return 1
        fixed = fix_source(text, included_names(text, os.path.dirname(os.path.abspath(args.file))))
        if "\r\n" in source:
            fixed = fixed.replace("\n", "\r\n")
        if fixed == source:
            stderr().print("Nothing to fix. You made me listen to that for nothing?!", style="magenta")
        else:
            write_atomically(args.file, fixed)
            stderr().print(Text.assemble(("fixed ", "bold green"), (args.file, "bold cyan")))
        return 0
    if args.command == "check" and rude:
        stderr().print(pet.draw("angry", "check", random.choice(GO_AWAY)))
        return 1
    try:
        visit = heart.Visit(stderr(), os.path.dirname(os.path.abspath(args.file)))
        if not visit.awake():
            return 1
        visit.greet()
    except state.StateError as e:
        stderr().print(str(e), style="bold red", markup=False)
        return 1
    try:
        code = compile_source(text, args.file, LEVELS[args.level], rude)
    except RawrError as e:
        if rude:
            stderr().print(pet.draw("angry", "error", "Theres a compile ewwow. Hmph."))
            return 1
        stderr().print(e.rich(text, args.file, highlight.line))
        mood = "angry" if e.others else "hmph"
        visit.done(False, mood, e.msg, "Just beg me to 'rawrx3 fix' it..." if e.fix else None)
        return 1

    if args.command == "check":
        stdout().print(Text("looks good :3", "bold green"))
        visit.done(True, "happy", args.file)
        return 0
    if args.command == "emit":
        visit.done(True, key=args.file)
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
        result = build_binary(code, output, cxx, color=stderr().is_terminal,
                              include_dir=os.path.dirname(os.path.abspath(args.file)))
        if result.returncode:
            fail("the C++ compiler failed (this is a rawrx3 bug, or youw incwuded C++):")
            stderr().print(Text.from_ansi(result.stderr))
            visit.done(False, key=args.file)
            return 1
        if not rude:
            visit.done(True, key=args.file)
        if args.command == "run":
            return run_program([output, *extra])
    stdout().print(Text.assemble(("built ", "bold green"), (output, "bold cyan")))
    return 0
