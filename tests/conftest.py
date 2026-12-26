import os
import subprocess

import pytest

from rawrx3.cli import build_binary, find_cxx
from rawrx3.compiler import compile_source
from rawrx3.errors import RawrError
from rawrx3.uwufy import add_sounds


@pytest.fixture(autouse=True)
def fresh_home(monkeypatch, tmp_path_factory):
    """Every test gets a compiler that remembers nothing."""
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("RAWRX3_CLOCK", "2026-06-01T12:00:00")  # never nap time
    return home


@pytest.fixture(autouse=True)
def plain_environment(monkeypatch):
    """Colors are decided per test, not by whoever runs the suite."""
    for name in ("FORCE_COLOR", "NO_COLOR", "TTY_COMPATIBLE", "COLUMNS"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="session")
def cxx():
    found = find_cxx()
    if not found:
        pytest.skip("no C++ compiler")
    return found


@pytest.fixture
def run(cxx, tmp_path):
    """Compile and run rawrx3 source; returns the CompletedProcess."""
    def go(source, stdin="", env=None, path=None):
        binary = str(tmp_path / ("program.exe" if os.name == "nt" else "program"))
        built = build_binary(compile_source(add_sounds(source), path), binary, cxx)
        assert built.returncode == 0, built.stderr
        clean = {k: v for k, v in os.environ.items() if k not in ("FORCE_COLOR", "NO_COLOR")}
        return subprocess.run([binary], input=stdin, capture_output=True, text=True,
                              encoding="utf-8", env={**clean, **(env or {})}, timeout=30)
    return go


def compile_error(source):
    """The message of the error that compiling `source` raises."""
    with pytest.raises(RawrError) as caught:
        compile_source(add_sounds(source))
    return caught.value.msg
