"""Finds the functions in an incwuded C++ header, so rawrx3 code can call them.

Only free functions at the top level with plain types are understood: integers,
float, double, bool, void, std::string, const char* and std::vector of those.
"""
import os
import re
from dataclasses import dataclass

from .types import BOOW, F64, STW, VOID, Type

SCALARS = {
    "i8": "int8_t|signed char", "u8": "uint8_t|unsigned char",
    "i16": "int16_t|short|short int", "u16": "uint16_t|unsigned short",
    "i32": "int|int32_t|signed|signed int", "u32": "uint32_t|unsigned|unsigned int",
    "i64": "int64_t|long|long int|long long|long long int|ptrdiff_t|ssize_t",
    "u64": "uint64_t|size_t|unsigned long|unsigned long long",
}
TYPES = {spelling: Type(name) for name, all_ in SCALARS.items() for spelling in all_.split("|")}
TYPES.update({"float": Type("f32"), "double": F64, "bool": BOOW, "string": STW, "char*": STW, "void": VOID})

NOISE = re.compile(r"""//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|^[ \t]*\#(?:\\\n|[^\n])*""",
                   re.S | re.M)
QUALIFIERS = re.compile(r"\[\[.*?\]\]|\b(?:static|inline|constexpr|extern)\b")
HEAD = re.compile(r"^(?P<ret>[^()=]+?[\s*&])(?P<name>[A-Za-z_]\w*)\s*\((?P<params>.*)\)\s*(?:noexcept)?$", re.S)


@dataclass
class Param:
    type: Type
    cpp: str  # how C++ spells it (the element type, for a vector)


@dataclass
class Function:
    name: str
    params: list      # of Param
    required: int     # arguments without a default
    ret: Param
    problem: str = "" # why rawrx3 cannot call it


def _clean(text):
    text = " ".join(text.replace("std::", "").split())
    return re.sub(r"\s*([*&<>])\s*", r"\1", text)


def _type(text):
    """A Param for a C++ type, or None if rawrx3 has nothing like it."""
    text = _clean(text)
    const = bool(re.search(r"\bconst\b", text))
    text = " ".join(re.sub(r"\bconst\b", " ", text).split())
    if text.endswith("&"):
        if not const:  # writing through it would be silently lost
            return None
        text = text[:-1].strip()
    if text == "char*" and not const:
        return None
    vector = re.fullmatch(r"vector<(.+)>", text)
    if vector:
        item = _type(vector[1])
        if not item or item.type.name == "void" or item.type.name == "list" or item.cpp == "char*":
            return None
        return Param(Type("list", (item.type,)), item.cpp)
    found = TYPES.get(text)
    if not found:
        return None
    return Param(found, "std::string" if text == "string" else text)


def _split(params):
    parts, depth, last = [], 0, 0
    for i, c in enumerate(params):
        depth += c in "<({[" 
        depth -= c in ">)}]"
        if c == "," and not depth:
            parts.append(params[last:i])
            last = i + 1
    parts.append(params[last:])
    return [p.strip() for p in parts if p.strip() not in ("", "void")]


def _function(head):
    head = " ".join(QUALIFIERS.sub(" ", head).split())
    match = HEAD.match(head)
    if not match or head.startswith(("template", "typedef", "using", "return")) or "operator" in head:
        return None
    ret, params, required, bad = _type(match["ret"]), [], 0, []
    if not ret:
        bad.append(match["ret"].strip())
    for text in _split(match["params"]):
        written, _, default = text.partition("=")
        written = written.strip()
        param = _type(written) or _type(re.sub(r"(?<=[\s*&>])[A-Za-z_]\w*$", "", written))
        if not param or param.type == VOID:
            bad.append(written)
        params.append(param)
        required += not default
    problem = f"rawrx3 has no type fow '{bad[0]}'" if bad else ""
    return Function(match["name"], params, required, ret, problem)


def functions(source):
    """name -> [Function] for every top level function of a header."""
    code = NOISE.sub(" ", source.replace("\r\n", "\n"))
    found, head, depth = {}, [], 0
    for token in re.split(r"([{};])", code):
        if depth:  # inside a body, a stwuct or a namespace
            depth += (token == "{") - (token == "}")
        elif token in ("{", ";"):
            text = "".join(head).strip()
            head = []
            if token == "{" and text == "extern":  # extern "C" { ... } hides nothing
                continue
            function = _function(text)
            if function:
                known = found.setdefault(function.name, [])
                if all(len(f.params) != len(function.params) or f.problem for f in known):
                    known.append(function)
            depth += token == "{"
        elif token == "}":
            head = []
        else:
            head.append(token)
    return found


INCLUDE = re.compile(r"""^[ \t]*(?:pwease|please)[ \t]+(?:incwude|include)[ \t]+["']([^"'\n]+)["']""", re.M)


def included_names(source, base, seen=None):
    """Names of the C++ functions a rawrx3 file incwudes. They keep their spelling."""
    seen = set() if seen is None else seen
    names = set()
    for file in INCLUDE.findall(source):
        path = os.path.realpath(os.path.join(base, file))
        if path in seen:
            continue
        seen.add(path)
        try:
            with open(path, encoding="utf-8-sig") as f:
                text = f.read()
        except (OSError, UnicodeDecodeError):
            continue
        if file.endswith(".rawr"):
            names |= included_names(text, os.path.dirname(path), seen)
        else:
            names |= set(functions(text))
    return names
