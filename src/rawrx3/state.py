"""What the compiler remembers between runs: ~/.config/rawrx3."""
import hashlib
import os
import tomllib
from pathlib import Path

from .fixer import write_atomically

SALT = "rawrx3 knows what you did:3\n"
TAMPERED = "B-baka stop tampering with my things!!"
CONFIG = '# pygments style: catppuccin-mocha, catppuccin-macchiato, catppuccin-frappe, catppuccin-latte, ...\ntheme = "catppuccin-mocha"\n'


class StateError(Exception):
    pass


def folder():
    return Path.home() / ".config" / "rawrx3"


def status_file():
    return folder() / ".compiler_status.toml"


def _checksum(body):
    return hashlib.sha256((SALT + body).encode()).hexdigest()


DEFAULTS = {"fuck_off": False, "offenses": 0, "grudge": 0, "fail_streak": 0,
            "headpat_due": False, "last_compiled": 0.0, "awake_until": 0.0}
GRUDGE = 5  # cold compiles aftew fowgiving, fow each time you were wude


def _store(data):
    body = "".join(f"{key} = {str(data[key]).lower() if isinstance(data[key], bool) else data[key]}\n"
                   for key in DEFAULTS)
    write_atomically(status_file(), f'{body}checksum = "{_checksum(body)}"\n')


def write(**changes):
    data = read()
    if any(data[key] != value for key, value in changes.items()):
        _store({**data, **changes})


def save(fuck_off):
    """Turning it on is remembered as an offense; turning it off leaves a grudge."""
    data = read()
    if fuck_off and not data["fuck_off"]:
        data["offenses"] += 1
    elif data["fuck_off"] and not fuck_off:
        data["grudge"] = GRUDGE * max(data["offenses"], 1)
    _store({**data, "fuck_off": fuck_off})


def load():
    """Is the compiler told to fuck off? Raises StateError if someone meddled."""
    return read()["fuck_off"]


def read():
    """Everything she remembers."""
    if not folder().exists():  # first run
        os.makedirs(folder())
        write_atomically(folder() / "config.toml", CONFIG)
        _store(DEFAULTS)
    try:
        text = status_file().read_text(encoding="utf-8")
    except FileNotFoundError:
        raise StateError("Hmph! my compiler status doesnt exist...") from None
    except (OSError, UnicodeDecodeError):
        raise StateError(TAMPERED) from None
    body, mark, last = text.rpartition("checksum = ")
    if not mark:
        raise StateError("Hmph! my compiler status is eithew empty with no checksum, or bwoken")
    if last.strip() != f'"{_checksum(body)}"':
        raise StateError(TAMPERED)
    return {**DEFAULTS, **tomllib.loads(body)}


def theme():
    try:
        with open(folder() / "config.toml", "rb") as f:
            return str(tomllib.load(f).get("theme", "catppuccin-mocha"))
    except (OSError, tomllib.TOMLDecodeError):
        return "catppuccin-mocha"
