"""Loads a program and everything it imports."""
import os

from .errors import RawrError
from .parser import Module, parse


def load(source, path=None, level=2):
    """Returns modules in dependency order; the main file is last."""
    order, loaded, loading, prefixes = [], {}, set(), set()

    def visit(module, key):
        loading.add(key)
        parse(module)
        for item in module.items:
            if item.kind in ("Fn", "Struct", "Trait"):
                module.top_names.add(item.name)
            elif item.kind == "Declare":
                module.top_names.add(item.name)
            elif item.kind == "Assign" and item.target.kind == "Name":
                module.top_names.add(item.target.name)
        base = os.path.dirname(module.path) if module.path else ""
        for dotted, alias, names, pos in module.requests:
            file = os.path.join(base, *dotted.split(".")) + ".rawr"
            real = os.path.realpath(file)
            if real in loading:
                raise RawrError(f"circulaw impowt of '{dotted}'", pos, module)
            if real not in loaded:
                try:
                    with open(file, encoding="utf-8-sig") as f:
                        text = f.read()
                except (OSError, UnicodeDecodeError):
                    raise RawrError(f"can't impowt '{dotted}': unable to read {file}", pos, module) from None
                stem = prefix = dotted.split(".")[-1]
                n = 1
                while prefix in prefixes:
                    n += 1
                    prefix = f"{stem}_{n}"
                prefixes.add(prefix)
                child = Module(text, file, prefix + ".", level)
                visit(child, real)
            child = loaded[real]
            if names is None:
                if module.imports.get(alias, child) is not child:
                    raise RawrError(f"two impowts awe named '{alias}', use 'as'", pos, module)
                module.imports[alias] = child
            else:
                for name in names:
                    if name not in child.top_names:
                        raise RawrError(f"'{dotted}' has no '{name}'", pos, module)
                    canonical = child.prefix + name
                    if name in module.top_names and name not in module.fwom:
                        # assigning to an imported globaw is fine, redefining is not
                        if any(i.kind in ("Fn", "Struct", "Trait", "Declare") and i.name == name
                               for i in module.items):
                            raise RawrError(f"'{name}' is both impowted and defined", pos, module)
                    if module.fwom.get(name, canonical) != canonical:
                        raise RawrError(f"'{name}' is impowted twice", pos, module)
                    module.fwom[name] = canonical
        loading.discard(key)
        loaded[key] = module
        order.append(module)

    visit(Module(source, path, level=level), os.path.realpath(path) if path else "<main>")
    return order
