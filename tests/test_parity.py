"""The C++ port in runtime.hpp must match uwufy.py exactly."""
import random
import re
import subprocess
from pathlib import Path

import pytest

from rawrx3.uwufy import uwufy_text

ROOT = Path(__file__).parent.parent
HEADER = ROOT / "src" / "rawrx3" / "runtime.hpp"
ECHO = """
int main() { std::string line; while (std::getline(std::cin, line)) std::cout << rawr::uwu(line) << "\\n"; }
"""


def corpus():
    rng = random.Random(1)
    letters = "rrrllllaeiouynnnkgwbstpthv"
    letters += letters.upper() + "_3 -.\\"
    lines = ["".join(rng.choice(letters) for _ in range(rng.randint(1, 14))) for _ in range(20000)]
    words = re.findall(r"\w+", (ROOT / "docs" / "uwufy.md").read_text(encoding="utf-8")
                       + (ROOT / "README.md").read_text(encoding="utf-8"))
    for style in (str, str.upper, str.title):
        lines += map(style, words)
    return lines + ["you your the this that what love please small little YOU Please tHe café"]


@pytest.fixture(scope="module")
def echo(cxx, tmp_path_factory):
    folder = tmp_path_factory.mktemp("parity")
    (folder / "echo.cpp").write_text(HEADER.read_text(encoding="utf-8") + ECHO, encoding="utf-8")
    subprocess.run([cxx, "-std=gnu++17", "-O1", str(folder / "echo.cpp"), "-o", str(folder / "echo")],
                   check=True)
    return str(folder / "echo")


def test_cpp_port_matches_python(echo):
    lines = corpus()
    got = subprocess.run([echo], input="\n".join(lines) + "\n", capture_output=True, text=True,
                         encoding="utf-8", check=True).stdout.split("\n")[:-1]
    assert len(got) == len(lines)
    wrong = [(a, uwufy_text(a), b) for a, b in zip(lines, got) if uwufy_text(a) != b]
    assert not wrong[:10]
