class RawrError(Exception):
    def __init__(self, msg, pos=None):
        super().__init__(msg)
        self.msg = msg
        self.pos = pos  # (line, column), both 1-based

    def render(self, source, filename):
        if not self.pos:
            return f"{filename}: uwu oh no: {self.msg}"
        line, col = self.pos
        lines = source.split("\n")
        text = lines[line - 1] if line <= len(lines) else ""
        return (f"{filename}:{line}:{col}: uwu oh no: {self.msg}\n"
                f"  {text}\n  {' ' * (col - 1)}^")
