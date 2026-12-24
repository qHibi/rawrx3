from rich.text import Text

from .tsundere import complain


class RawrError(Exception):
    def __init__(self, msg, pos=None, module=None):
        super().__init__(msg)
        self.msg = msg
        self.pos = pos  # (line, column), both 1-based
        self.module = module  # the file the error is in, if known

    def render(self, source, filename):
        return self.rich(source, filename).plain

    def rich(self, source, filename):
        """The message as colored text; `.plain` is the uncolored form."""
        if self.module is not None and self.module.path:
            source, filename = self.module.source, self.module.path
        opener, closer = complain(self.msg)
        out = Text().append(filename, "bold cyan")
        if not self.pos:
            out.append(": ").append(opener, "bold red").append(f" {self.msg}", "yellow")
            return out.append(f"\n  {closer}", "italic magenta")
        line, col = self.pos
        lines = source.split("\n")
        text = lines[line - 1] if line <= len(lines) else ""
        out.append(":").append(f"{line}:{col}", "bold yellow").append(": ")
        out.append(opener, "bold red").append(f" {self.msg}\n", "yellow")
        out.append(f"  {text}\n", "bright_white").append(f"  {' ' * (col - 1)}")
        out.append("^", "bold magenta")
        return out.append(f"\n  {closer}", "italic magenta")
