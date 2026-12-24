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
int main() { std::string line; while (std::getline(std::cin, line)) std::cout << rawr::uwu(line, LEVEL) << "\\n"; }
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


@pytest.fixture(scope="module", params=[1, 2, 3], ids=["smol", "uwu", "sugoi"])
def echo(request, cxx, tmp_path_factory):
    folder = tmp_path_factory.mktemp("parity")
    (folder / "echo.cpp").write_text(HEADER.read_text(encoding="utf-8") + ECHO.replace("LEVEL", str(request.param)), encoding="utf-8")
    subprocess.run([cxx, "-std=gnu++17", "-O1", str(folder / "echo.cpp"), "-o", str(folder / "echo")],
                   check=True)
    return str(folder / "echo"), request.param


def test_cpp_port_matches_python(echo):
    binary, level = echo
    lines = corpus() + ["cat " * 40 + "yay!", "c-cat " * 20]
    got = subprocess.run([binary], input="\n".join(lines) + "\n", capture_output=True, text=True,
                         encoding="utf-8", check=True).stdout.split("\n")[:-1]
    assert len(got) == len(lines)
    wrong = [(a, uwufy_text(a, level), b) for a, b in zip(lines, got) if uwufy_text(a, level) != b]
    assert not wrong[:10]
