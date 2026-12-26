"""Loads a program and everything it imports."""
import os
import re

from .cheader import functions
from .errors import RawrError
from .parser import Module, parse
from .uwufy import is_uwu, uwufy_identifier

STD = os.path.join(os.path.dirname(__file__), "std")
ALIASES = {"pwelude": "prelude", "itewatows": "itewators", "vectors": "vectows", "vector": "vectows",
           "printing": "pwinting", "filesystem": "fiwesystem", "fs": "fiwesystem",
           "argparse": "awgpawse", "strings": "stwings",
           "iterators": "itewators", "collections": "cowwections"}
PRELUDE = {"pwint", "len", "uwu", "panic", "str", "Some", "Ok", "Err", "weak"}
# built into the compiler, but only after they are impowted
NATIVES = {"nya.prelude": PRELUDE, "nya.sys": {"read_line", "read_line_raw"},
           "nya.gc": {"gc_live"},
           "nya.itewators": {"range", "map", "fiwtew", "enumewate"}}
RUDE_DIRECTIVE = re.compile(r"""^[ \t]*(?:pwease|please)[ \t]+["']FUCK OFF["']""", re.M)


def std_exports():
    """name -> the standard library module that has it, for hints."""
    found = {name: module for module, names in NATIVES.items() for name in names}
    for file in sorted(os.listdir(STD)):
        with open(os.path.join(STD, file), encoding="utf-8") as f:
            for name in re.findall(r"^(?:fn |stwuct |enyum )?(?!pwivate)([A-Za-z_]\w*)(?=[(<: ])", f.read(), re.M):
                found.setdefault(name, "nya." + file.removesuffix(".rawr"))
    return found


def filename_problem(path):
    """The uwu version of a file name that is not uwu enough, or None."""
    stem, extension = os.path.splitext(os.path.basename(path))
    fixed = re.sub(r"[A-Za-z_][A-Za-z0-9_]*",
                   lambda m: m.group() if is_uwu(m.group()) else uwufy_identifier(m.group()), stem)
    return None if fixed == stem else fixed + extension


def load(source, path=None, level=2, rude=False, problems=None, packages=None):
    """Returns modules in dependency order; the main file is last."""
    order, loaded, loading, prefixes = [], {}, set(), set()
    packages = packages or {}  # name -> source folder of a dependency
    problems = [] if problems is None else problems

    def read(file, what, pos, module):
        try:
            with open(file, encoding="utf-8-sig") as f:
                return f.read()
        except (OSError, UnicodeDecodeError):
            raise RawrError(f"can't {what}: unable to read {file}{unrenamed(file)}", pos, module) from None

    def unrenamed(file):
        """`fix` uwufies names in impowts, but nyot the files they point at."""
        folder, wanted = os.path.split(file)
        try:
            for old in sorted(os.listdir(folder or ".")):
                stem, ext = os.path.splitext(old)
                if ext == ".rawr" and old != wanted and uwufy_identifier(stem) + ext == wanted:
                    return f" (wename {old} to {wanted})"
        except OSError:
            pass
        return ""

    def resolve(dotted, base):
        parts = dotted.split(".")
        if parts[0] == "nya" and len(parts) == 2:
            name = ALIASES.get(parts[1], parts[1])
            return os.path.join(STD, name + ".rawr"), "nya." + name
        if parts[0] in packages:  # `impowt toy` or `impowt toy.moduwe`
            return os.path.join(packages[parts[0]], *(parts[1:] or parts)) + ".rawr", None
        return os.path.join(base, *parts) + ".rawr", None

    def visit(module, key):
        loading.add(key)
        parse(module)
        if module.path and not (module.rude or module.trusted):
            better = filename_problem(module.path)
            if better:
                module.problems.append(RawrError(
                    f"'{os.path.basename(module.path)}' is nyot an uwu file nyame, call it '{better}'",
                    (1, 1), module, soft=True))
        for item in module.items:
            if item.kind in ("Fn", "Struct", "Trait", "Declare"):
                module.top_names.add(item.name)
            elif item.kind == "Assign" and item.target.kind == "Name":
                module.top_names.add(item.target.name)
            elif item.kind == "Multi":
                module.top_names |= {t.name for t in item.targets if t.kind == "Name"}
        base = os.path.dirname(module.path) if module.path else ""

        for name, pos in module.includes:
            file = os.path.join(base, name)
            real = os.path.realpath(file)
            text = read(file, f"incwude '{name}'", pos, module)
            if not name.endswith(".rawr"):
                module.cpp_includes.append(text)
                continue
            if real in loading:
                raise RawrError(f"circulaw incwude of '{name}'", pos, module)
            if real not in loaded:
                child = Module(text, file, module.prefix, level, module.rude, False, problems)
                visit(child, real)
                module.top_names |= child.top_names
                module.private |= child.private

        for dotted, alias, names, pos in module.requests:
            file, std = resolve(dotted, base)
            real = os.path.realpath(file)
            if real in loading:
                raise RawrError(f"circulaw impowt of '{dotted}'", pos, module)
            if real not in loaded:
                text = read(file, f"impowt '{dotted}'", pos, module)
                stem = prefix = dotted.split(".")[-1]
                n = 1
                while prefix in prefixes:
                    n += 1
                    prefix = f"{stem}_{n}"
                prefixes.add(prefix)
                child = Module(text, file, prefix + ".", level, module.rude, std is not None, problems)
                child.natives = {name: name for name in NATIVES.get(std, ())}
                child.top_names |= set(child.natives)
                visit(child, real)
            child = loaded[real]
            if names is None:
                if module.imports.get(alias, child) is not child:
                    raise RawrError(f"two impowts awe named '{alias}', use 'as'", pos, module)
                module.imports[alias] = child
                continue
            for name, local in names:
                if name in child.private:
                    raise RawrError(f"'{name}' is pwivate to '{dotted}', hands off!", pos, module)
                if name not in child.top_names:
                    raise RawrError(f"'{dotted}' has no '{name}'", pos, module)
                if name in child.natives:
                    module.natives[local] = name
                    continue
                canonical = child.prefix + name
                if local in module.top_names and local not in module.fwom:
                    # assigning to an imported globaw is fine, redefining is not
                    if any(i.kind in ("Fn", "Struct", "Trait", "Declare") and i.name == local
                           for i in module.items):
                        raise RawrError(f"'{local}' is both impowted and defined", pos, module)
                if module.fwom.get(local, canonical) != canonical:
                    raise RawrError(f"'{local}' is impowted twice", pos, module)
                module.fwom[local] = canonical
        loading.discard(key)
        loaded[key] = module
        order.append(module)

    main = Module(source, path, level=level, rude=rude, problems=problems)
    visit(main, os.path.realpath(path) if path else "<main>")
    # names that come from C++ keep their C++ spelling
    foreign = {name for m in order for text in m.cpp_includes for name in functions(text)}
    problems[:] = [p for p in problems if p.name not in foreign]
    return order
