"""The Bad Apple player, and the clock, sleep and escape it needed."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from rawrx3.fixer import fix_source

PLAYER = Path(__file__).parent.parent / "examples" / "pwojects" / "badappwe" / "main.rawr"


def test_clock_sleep_and_escape(run):
    source = """fwom n-nya.sys~ impowt miwwis, sweep_ms :3
befowe = miwwis() :3
sweep_ms(30) :3
pwint(miwwis() minyus befowe >= 30) :3
pwint("\\e[0m") :3
"""
    assert run(fix_source(source)).stdout == "Twue\n\x1b[0m\n"


def test_exit_code(run):
    source = """fwom n-nya.sys~ impowt exit :3
exit(3) :3
"""
    assert run(fix_source(source)).returncode == 3


def play(*args):
    return subprocess.run([sys.executable, "-m", "rawrx3", "run", str(PLAYER), "--", *args],
                          capture_output=True, text=True, encoding="utf-8", timeout=120)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_player_draws_every_frame(tmp_path):
    video = tmp_path / "half white.mkv"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=white:s=32x48:r=10:d=0.5",
                    "-vf", "pad=64:48:0:0:black", "-c:v", "ffv1", str(video)], check=True)
    done = play(str(video), "--width", "16", "--fps", "10")
    assert done.returncode == 0, done.stderr
    frames = done.stdout.split("\x1b[H")[1:]
    assert len(frames) == 5
    assert frames[0].split("\n")[:6] == ["█" * 8 + " " * 8] * 6
    assert done.stdout.endswith("\x1b[?25h")


def test_player_says_what_is_wrong(tmp_path):
    assert play().returncode == 2
    missing = play(str(tmp_path / "no.mp4"))
    assert missing.returncode == 1
    assert "can't open" in missing.stderr


def fake_ffplay(tmp_path, monkeypatch, script):
    """Stand in for ffplay, so sound can be tested without a sound card."""
    tool = tmp_path / "bin" / "ffplay"
    tool.parent.mkdir()
    tool.write_text("#!/bin/sh\n" + script)
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tool.parent}{os.pathsep}{os.environ['PATH']}")


def short_video(tmp_path, seconds):
    video = tmp_path / "white.mkv"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"color=white:s=64x48:r=10:d={seconds}", "-c:v", "ffv1", str(video)], check=True)
    return str(video)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_pictures_wait_for_a_slow_sound_device(tmp_path, monkeypatch):
    # two seconds to "open the speakers", then the song is already 100s in:
    # the player must follow that clock and skip the pictures before it
    fake_ffplay(tmp_path, monkeypatch, """
printf '    nan    :  0.000 aq=    0KB \\r' >&2
sleep 2
printf '   1.00 M-A:  0.000 aq=   16KB \\r' >&2
sleep 3
""")
    video = short_video(tmp_path, 2)
    play(str(video), "--width", "16", "--fps", "10")  # build once, outside the timing
    start = time.monotonic()
    done = play(video, "--width", "16", "--fps", "10", "--sound")
    assert done.returncode == 0, done.stderr
    assert time.monotonic() - start >= 2
    # one second of the twenty pictures had already gone by
    assert 9 <= done.stdout.count("\x1b[H") <= 12


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_no_sound_still_plays(tmp_path, monkeypatch):
    fake_ffplay(tmp_path, monkeypatch, "exit 1\n")
    done = play(short_video(tmp_path, 1), "--width", "16", "--fps", "10", "--sound")
    assert done.returncode == 0, done.stderr
    assert done.stdout.count("\x1b[H") >= 8
    assert "siwent" in done.stderr
