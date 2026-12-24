"""Colored terminal output. rich turns colors off when piped and honors NO_COLOR / FORCE_COLOR."""
import sys

from rich.console import Console
from rich.text import Text

from .tsundere import complain


def stdout():
    return Console(file=sys.stdout, highlight=False, soft_wrap=True)


def stderr():
    return Console(file=sys.stderr, highlight=False, soft_wrap=True)


def fail(message):
    opener, _ = complain(str(message))
    stderr().print(Text.assemble((f"{opener} ", "bold red"), (str(message), "yellow")))
    return 1
