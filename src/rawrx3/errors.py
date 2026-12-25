"""Compile errors. One exception can carry every mistake found in a run."""
from rich.text import Text

from .tsundere import complain

LIMIT = 20


class RawrError(Exception):
    def __init__(self, msg, pos=(0, 0), module=None, fix=None, soft=False):
        super().__init__(msg)
        self.msg, self.pos, self.module = msg, pos, module
        self.fix = fix    # (start column, end column, replacement) on the error's line
        self.soft = soft  # a style mistake: the code can still be checked further
        self.others = []
        self.name = None  # the name an "is nyot uwu" complaint is about

    def all(self):
        return [self, *self.others]

    def render(self, source, filename):
        return self.rich(source, filename).plain

    def rich(self, source, filename, highlight=None):
        out = Text()
        for error in self.all():
            if out:
                out.append("\n\n")
            out.append_text(error._one(source, filename, highlight))
        if self.others:
            out.append(f"\n\n{len(self.all())} mistakes. ", style="bold red")
            out.append("Seriously?!", style="italic magenta")
        return out

    def _one(self, source, filename, highlight):
        if self.module and self.module.path:
            source, filename = self.module.source, self.module.path
        (line, col), lines = self.pos, source.split("\n")
        opener, closer = complain(self.msg)
        out = Text()
        out.append(f"{filename}:{line}:{col}: ", style="bold cyan")
        out.append(f"{opener} ", style="bold red")
        out.append(self.msg, style="bold yellow")
        if 0 < line <= len(lines):
            text = lines[line - 1].rstrip("\r")
            out.append("\n\n    ")
            out.append_text(highlight(text) if highlight else Text(text, style="bright_white"))
            out.append("\n    " + " " * (col - 1))
            out.append("^", style="bold red")
            if self.fix:
                start, end, new = self.fix
                out.append(f"\n  - {text}", style="red")
                out.append(f"\n  + {text[:start - 1]}{new}{text[end - 1:]}", style="green")
        out.append(f"\n    {closer}", style="italic magenta")
        return out


def bundle(problems):
    """One error to raise for a list of them, in reading order."""
    unique = {}
    for p in problems:
        unique.setdefault((id(p.module), p.pos, p.msg), p)
    ordered = sorted(unique.values(), key=lambda p: p.pos)[:LIMIT]
    first = ordered[0]
    first.others = ordered[1:]
    return first
