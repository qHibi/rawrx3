"""`rawrx3 fix`: uwu names, missing pweases and cat sounds."""
import os
import tempfile

from .errors import RawrError
from .lexer import HINTS, RENAMED, RESERVED
from .parser import Module, parse
from .uwufy import (_placeholders, add_sounds, is_uwu, scan, strip_stutter,
                    uwufy_identifier)


def _names(source, keep=frozenset()):
    """Rewrite only the names and keywords that are not uwu enough."""
    out = []
    for kind, text, _ in scan(source):
        if kind == "string" and text[0] in "\"'":
            text = _placeholders(text, lambda code: _names(code, keep))
        elif kind == "ident":
            name = strip_stutter(text)
            if name == "import":
                new = "impowt"
            elif name in RENAMED:
                new = RENAMED[name]
            elif name in keep or name in RESERVED or name in HINTS or is_uwu(name):
                new = name
            else:
                new = uwufy_identifier(name)
            text = text[:len(text) - len(name)] + new
        out.append(text)
    return "".join(out)


def _pweases(source):
    """Say pwease wherever it was forgotten."""
    module = Module(source)
    try:
        parse(module)
    except RawrError:
        return source
    lines = source.split("\n")
    for line, column in sorted(set(module.impolite), reverse=True):
        lines[line - 1] = lines[line - 1][:column - 1] + "pwease " + lines[line - 1][column - 1:]
    return "\n".join(lines)


def _hints(source, keep):
    """Apply the `+` line of every mistake that shows one."""
    for _ in range(100):  # only so many awe wepowted at a time
        module = Module(source)
        try:
            parse(module)
            found = module.problems
        except RawrError as error:
            found = [*module.problems, *error.all()]
        edits = {(e.pos[0], e.fix) for e in found if e.fix and not (e.module and e.module.path)}
        lines, done = source.split("\n"), {}
        for line, (start, end, new) in sorted(edits, reverse=True):
            if lines[line - 1][start - 1:end - 1] in keep:
                continue
            if end <= done.get(line, end):  # ovewlapping ones wait fow the nyext wound
                lines[line - 1] = lines[line - 1][:start - 1] + new + lines[line - 1][end - 1:]
                done[line] = start
        changed = "\n".join(lines)
        if changed == source:
            break
        source = changed
    return source


def fix_source(source, keep=frozenset()):
    """`keep` holds names that must stay as they are (C++ functions)."""
    # pwease counts as a name for the sound schedule, so sounds go last
    return add_sounds(_pweases(add_sounds(_hints(_names(source, keep), keep))))


def write_atomically(path, text):
    """Replace `path` in one step: it holds either the old text or the new."""
    target = os.path.realpath(path)
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(target), prefix=".rawr-")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        if os.path.exists(target):
            os.chmod(temporary, os.stat(target).st_mode & 0o7777)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
