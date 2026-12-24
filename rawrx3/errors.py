class RawrError(Exception):
    def __init__(self, msg, pos=None, module=None):
        super().__init__(msg)
        self.msg = msg
        self.pos = pos  # (line, column), both 1-based
        self.module = module  # the file the error is in, if known

    def render(self, source, filename):
        if self.module is not None and self.module.path:
            source, filename = self.module.source, self.module.path
        if not self.pos:
            return f"{filename}: uwu oh no: {self.msg}"
        line, col = self.pos
        lines = source.split("\n")
        text = lines[line - 1] if line <= len(lines) else ""
        return (f"{filename}:{line}:{col}: uwu oh no: {self.msg}\n"
                f"  {text}\n  {' ' * (col - 1)}^")
