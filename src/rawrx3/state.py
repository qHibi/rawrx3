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


def save(fuck_off):
    body = f"fuck_off = {str(fuck_off).lower()}\n"
    write_atomically(status_file(), f'{body}checksum = "{_checksum(body)}"\n')


def load():
    """Is the compiler told to fuck off? Raises StateError if someone meddled."""
    if not folder().exists():  # first run
        os.makedirs(folder())
        write_atomically(folder() / "config.toml", CONFIG)
        save(False)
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
    return tomllib.loads(body).get("fuck_off", False)


def theme():
    try:
        with open(folder() / "config.toml", "rb") as f:
            return str(tomllib.load(f).get("theme", "catppuccin-mocha"))
    except (OSError, tomllib.TOMLDecodeError):
        return "catppuccin-mocha"
