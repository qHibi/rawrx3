import argparse
import difflib
import os
import subprocess
import tempfile
from pathlib import Path

from rich.text import Text

from rawrx3.cli import build_binary, find_cxx
from rawrx3.compiler import compile_source
from rawrx3.console import fail, stdout
from rawrx3.errors import RawrError

DIFF_STYLES = {"+++": "bold", "---": "bold", "@@": "cyan", "+": "green", "-": "red"}


def find_project_root(start: Path) -> Path:
    for directory in (start, *start.parents):
        if (directory / "pyproject.toml").is_file():
            return directory
    return Path.cwd()


def run_rawr_file(rawr_path: Path, cxx: str) -> tuple[bool, str]:
    try:
        source = rawr_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        return False, f"uwu oh no: {e}"

    try:
        cpp_code = compile_source(source, str(rawr_path))
    except RawrError as e:
        return False, e.render(source, str(rawr_path))

    with tempfile.TemporaryDirectory() as tmp:
        binary_name = "program.exe" if os.name == "nt" else "program"
        output = os.path.join(tmp, binary_name)
        build_result = build_binary(cpp_code, output, cxx)
        if build_result.returncode != 0:
            return (
                False,
                "uwu oh no: the C++ compiler failed:\n" + build_result.stderr,
            )

        # snapshots compare plain text, whatever the terminal wants
        env = {k: v for k, v in os.environ.items() if k != "FORCE_COLOR"}
        run_result = subprocess.run(
            [output],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**env, "NO_COLOR": "1"},
        )
        if run_result.returncode != 0:
            detail = f"program exited with status {run_result.returncode}"
            if run_result.stderr:
                detail += f"\n{run_result.stderr}"
            return False, detail

        return True, run_result.stdout


def report(label: str, style: str, message: str) -> None:
    stdout().print(Text.assemble((label, style), " ", message))


def show_diff(expected: str, actual: str, fromfile: str, tofile: str) -> None:
    for line in difflib.unified_diff(
        expected.splitlines(), actual.splitlines(), fromfile, tofile, lineterm=""
    ):
        style = next((s for p, s in DIFF_STYLES.items() if line.startswith(p)), "dim")
        stdout().print(Text(line, style))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Snapshot test runner for *.rawr files")
    ap.add_argument(
        "-overwrite",
        "--overwrite",
        action="store_true",
        help="overwrite each .stdout file with the program's output",
    )
    ap.add_argument(
        "--cxx",
        help="C++ compiler (default: $CXX, g++, clang++, c++)",
    )
    args = ap.parse_args(argv)

    cxx = find_cxx(args.cxx)
    if not cxx:
        return fail("no C++ compiler found (need g++ or clang++)")

    root = find_project_root(Path(__file__).resolve().parent)
    tests_dir = root / "tests"
    rawr_files = sorted(tests_dir.rglob("*.rawr"))

    if not rawr_files:
        report("EMPTY", "bold yellow", f"no *.rawr files found in {tests_dir}")
        return 0

    passed = 0
    failed = 0
    updated = 0

    for rawr_path in rawr_files:
        rel = str(rawr_path.relative_to(root))
        stdout_path = rawr_path.with_name(f".{rawr_path.name}").with_suffix(".stdout")
        stdout_rel = str(stdout_path.relative_to(root))

        ok, actual = run_rawr_file(rawr_path, cxx)
        if not ok:
            failed += 1
            report("FAIL", "bold red", rel)
            stdout().print(Text(actual, "yellow"))
            continue

        if args.overwrite:
            stdout_path.write_text(actual, encoding="utf-8", newline="\n")
            updated += 1
            report("UPDATED", "bold blue", stdout_rel)
            continue

        if not stdout_path.is_file():
            failed += 1
            report("FAIL", "bold red", f"{rel}: missing {stdout_rel} (run with -overwrite to create it)")
            continue

        expected = stdout_path.read_text(encoding="utf-8")
        if actual == expected:
            passed += 1
            report("PASS", "bold green", rel)
        else:
            failed += 1
            report("FAIL", "bold red", rel)
            show_diff(expected, actual, stdout_rel, f"{rel} (actual stdout)")

    stdout().print(
        Text.assemble(
            "\n",
            ("Summary: ", "bold"),
            (f"{passed} passed", "bold green"),
            ", ",
            (f"{updated} updated", "bold blue"),
            ", ",
            (f"{failed} failed", "bold red" if failed else "magenta"),
        )
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
