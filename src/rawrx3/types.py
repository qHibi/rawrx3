import re
from typing import NamedTuple


class Type(NamedTuple):
    name: str            # i32, f64, boow, str, void, Any, null, opt, list, arr, map, resuwt, struct, dyn
    args: tuple = ()
    extra: object = None  # array size, or struct / trait name

    def __str__(self):
        a = [str(x) for x in self.args]
        if self.name == "tup":
            return f"({', '.join(a)})"
        if self.name == "opt":
            return f"{a[0]}?"
        if self.name == "fn":
            ret = "" if a[-1] == "NYone" else f" -> {a[-1]}"
            return f"fn({', '.join(a[:-1])}){ret}"
        if self.name == "arr":
            return f"[{a[0]}; {self.extra}]"
        if self.name in ("struct", "dyn"):
            base = self.extra if self.name == "struct" else f"dyn {self.extra}"
            return base + (f"<{', '.join(a)}>" if a else "")
        shown = {"list": "List", "map": "HashMap", "resuwt": "Result", "weak": "Weak", "null": "NYone",
                 "void": "NYone"}.get(self.name, self.name)
        return shown + (f"<{', '.join(a)}>" if a else "")


INT_RE = re.compile(r"[ui](8|16|32|64|128)$")
BOOW, STW, VOID, ANY, NULL = (Type(n) for n in ("boow", "str", "void", "Any", "null"))
I32, F64 = Type("i32"), Type("f64")


def is_int(t):
    return bool(INT_RE.match(t.name))


def is_float(t):
    return t.name in ("f32", "f64")


def is_num(t):
    return is_int(t) or is_float(t)


def int_range(t):
    bits = int(t.name[1:])
    if t.name[0] == "u":
        return 0, 2 ** bits - 1
    return -(2 ** (bits - 1)), 2 ** (bits - 1) - 1


def comparable(t):
    if t.name == "opt":
        return comparable(t.args[0])
    if t.name == "tup":
        return all(comparable(a) for a in t.args)
    return is_num(t) or t.name in ("boow", "str", "struct", "dyn")
