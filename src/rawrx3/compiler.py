"""Type checks a rawrx3 program and emits C++17.

Checking and code generation happen in one pass. Generics are monomorphized:
every concrete instantiation is checked and emitted as its own C++ function or
struct. Every sub-expression is stored in a temporary, so evaluation order is
always left to right (C++ alone does not promise that).
"""
import os
import re

from . import cheader
from .errors import LIMIT as ERROR_LIMIT, RawrError, bundle
from .modules import PRELUDE, RUDE_DIRECTIVE, load, std_exports
from .parser import Node
from .words import BUILTINS
from .types import (ANY, BOOW, F64, I32, INT_RE, NULL, STW, VOID, Type, comparable,
                    int_range, is_float, is_int, is_num)

LIMIT = 100  # max generic instantiations, guards against infinite recursion
BUILTIN_TYPES = {"boow", "str", "f32", "f64", "Any", "auto", "List", "HashMap",
                 "Result", "Sewf", "Weak", "chawacter", "int", "any"}
INFERRED = ("auto", "any")  # written types that mean "wowk it out"
ALIAS_TYPES = {"chawacter": STW, "int": I32}
STUTTERED = re.compile(r"([a-z])-(?=\1)\w+", re.I)

# name -> (parameter types, return type, C++ with {0} for the string)
STR_METHODS = {
    "contains": ((STW,), BOOW, "(rawr::ny::find({0}, {1}) >= 0)"),
    "find": ((STW,), I32, "rawr::ny::find({0}, {1})"),
    "count": ((STW,), I32, "rawr::ny::count({0}, {1})"),
    "split": ((STW,), Type("list", (STW,)), "rawr::ny::split({0}, {1})"),
    "slice": ((I32, I32), STW, "rawr::ny::slice({0}, {1}, {2})"),
    "repwace": ((STW, STW), STW, "rawr::ny::replace({0}, {1}, {2})"),
    "stawts_with": ((STW,), BOOW, "({0}.compare(0, {1}.size(), {1}) == 0)"),
    "ends_with": ((STW,), BOOW, "rawr::ny::ends_with({0}, {1})"),
    "twim": ((), STW, "rawr::ny::trim({0})"),
    "uppew": ((), STW, "rawr::ny::upper({0})"),
    "wowew": ((), STW, "rawr::ny::lower({0})"),
    "chaw_code": ((), I32, "rawr::ny::chaw_code({0})"),
    "pawse_int": ((), Type("opt", (Type("i64"),)), "rawr::ny::parse_int({0})"),
    "pawse_fwoat": ((), Type("opt", (F64,)), "rawr::ny::parse_float({0})"),
}
CHAR_AT = ("chaw_at", "chawAt", "charAt")
FILTERS = ("fiwtew", "filter")


def err(msg, node):
    if node is None:
        raise RawrError(msg)
    raise RawrError(msg, node.pos, node.mod)


def canon(node, name):
    """The program wide name of `name` as written where `node` is."""
    mod = node.mod
    if "." in name:
        alias, rest = name.split(".", 1)
        if rest in mod.imports[alias].private:
            err(f"'{rest}' is pwivate to '{alias}', hands off!", node)
        return mod.imports[alias].prefix + rest
    return mod.fwom.get(name, mod.prefix + name)


def mangle(name):
    return name.replace(".", "__")


def walk(node):
    """Every parser node inside `node` (a Node, list or tuple)."""
    if isinstance(node, Node):
        yield node
        for key, value in node.__dict__.items():
            if key != "mod":
                yield from walk(value)
    elif isinstance(node, (list, tuple)):
        for x in node:
            yield from walk(x)


def boxed_names(stmts):
    """Names that a closure uses AND something assigns: these live in a Cell,
    so the closure and its surroundings see the same vawiable."""
    nodes = list(walk(stmts))
    assigned = {n.target.name for n in nodes if n.kind == "Assign" and n.target.kind == "Name"}
    assigned |= {t.name for n in nodes if n.kind == "Multi" for t in n.targets if t.kind == "Name"}
    captured = {m.name for n in nodes if n.kind == "Lambda" for m in walk(n.body) if m.kind == "Name"}
    return assigned & captured


def gives_value(node):
    """Is there a `retuwn something` in here (closures not counted)?"""
    if isinstance(node, Node):
        if node.kind == "Lambda":
            return False
        if node.kind == "Return" and node.value is not None:
            return True
        return any(gives_value(v) for k, v in node.__dict__.items() if k != "mod")
    return isinstance(node, (list, tuple)) and any(gives_value(x) for x in node)


def made(kind, like, **fields):
    """A node the compiler makes up, written where `like` is."""
    node = Node(kind, like.pos, **fields)
    node.mod = like.mod
    return node


def source_of(node):
    """A short rawrx3 spelling of an expression, for hints."""
    if node.kind == "Name":
        return node.name
    if node.kind == "Field":
        return f"{source_of(node.value)}.{node.name}"
    if node.kind == "Index":
        return f"{source_of(node.value)}[{source_of(node.index)}]"
    if node.kind == "Int":
        return str(node.value)
    if node.kind == "Call":
        if node.purred:
            return f"({source_of(node.func)}) *purrs*"
        return f"{source_of(node.func)}({'...' if node.args else ''})"
    return "object"


def cliteral(text):
    data = text.encode("utf-8", "surrogatepass")
    return '"' + "".join(chr(b) if 32 <= b < 127 and b not in (34, 92, 63) else f"\\{b:03o}" for b in data) + '"'


def cstring(text):
    data = text.encode("utf-8", "surrogatepass")
    out = "".join(chr(b) if 32 <= b < 127 and b not in (34, 92, 63) else f"\\{b:03o}" for b in data)
    return f'std::string("{out}", {len(data)})'


OPT_STR, STRINGS = Type("opt", (STW,)), Type("list", (STW,))
NATIVE_SIGNATURES = {  # name -> (parameter types, return type)
    **{name: ((F64,), F64) for name in
       "sqrt cbrt sin cos tan asin acos atan exp log log2 log10 floor ceil round trunc".split()},
    "pow": ((F64, F64), F64), "atan2": ((F64, F64), F64), "fmod": ((F64, F64), F64),
    "write": ((STW,), VOID), "ewrite": ((STW,), VOID), "flush": ((), VOID),
    "stdin_done": ((), BOOW), "read_all": ((), STW), "paint": ((STW, STW), STW),
    "read_file": ((STW,), OPT_STR), "write_file": ((STW, STW, BOOW), BOOW),
    "exists": ((STW,), BOOW), "is_dir": ((STW,), BOOW), "remove": ((STW,), BOOW),
    "mkdir": ((STW,), BOOW), "list_dir": ((STW,), STRINGS),
    "args": ((), STRINGS), "exit": ((I32,), VOID),
    "millis": ((), Type("i64")), "sleep": ((Type("i64"),), VOID),
    "split": ((STW, STW), STRINGS), "find": ((STW, STW), I32), "slice": ((STW, I32, I32), STW),
    "parse_int": ((STW,), Type("opt", (Type("i64"),))), "parse_float": ((STW,), Type("opt", (F64,))),
}


class Cascade(Exception):
    """A mistake caused by an earlier one; saying it again helps nobody."""


class Struct:
    def __init__(self, t, cname, decl):
        self.type, self.cname, self.decl = t, cname, decl
        self.fields = {}
        self.methods = {}  # name -> (fn node, type env)
        self.traits = []
        self.sigs = {}     # name -> (cname, param types, return type)
        self.variants = None  # enyums: vawiant name -> fiewd types


class Ctx:
    """State of the function currently being compiled."""

    def __init__(self, env, ret, scope, top=False):
        self.env, self.ret, self.top = env, ret, top
        self.scopes = [scope]
        self.lines = []
        self.writable = set()  # names declared with globaw
        self.boxed = set()     # locals shared with closures
        self.loops = 0


class Compiler:
    def __init__(self, modules, level=2):
        self.level = level
        self.modules = modules
        self.problems, self.poisoned = [], set()
        self.foreign = {}  # C++ functions from incwuded headers
        for m in modules:
            for text in m.cpp_includes:
                self.foreign.update(cheader.functions(text))
        self.fns, self.structs, self.traits, self.impls = {}, {}, {}, {}
        self.counter = 0
        self.globals = {}
        self.struct_insts, self.fn_insts = {}, {}
        self.jobs, self.pending = [], []
        self.trait_sigs = {}
        self.out_protos, self.out_funcs, self.out_globals = [], [], []
        self.collect([item for m in modules for item in m.items])

    def fresh(self, base="t"):
        self.counter += 1
        return f"{mangle(base)}_{self.counter}"

    def emit(self, line):
        self.ctx.lines.append(line)

    def tmp(self, t, code):
        name = self.fresh()
        self.emit(f"{self.cpp(t)} {name} = {code};")
        return name

    # ================================================== declarations
    def collect(self, items):
        names = set()
        for item in items:
            table = {"Fn": self.fns, "Struct": self.structs, "Trait": self.traits}.get(item.kind)
            if table is not None:
                key = item.mod.prefix + item.name
                if key in names:
                    err(f"'{item.name}' is defined twice", item)
                if item.name in BUILTINS | BUILTIN_TYPES or INT_RE.match(item.name):
                    err(f"'{item.name}' is a buiwt-in name", item)
                if item.name in item.mod.imports:
                    err(f"'{item.name}' is awready an impowted module", item)
                names.add(key)
                table[key] = item
        for item in items:
            if item.kind == "Impl":
                self.impls.setdefault(canon(item.target, item.target.name), []).append(item)
        for name, impls in self.impls.items():
            if name not in self.structs:
                err(f"no stwuct named '{name}'", impls[0])
            decl = self.structs[name]
            seen, implemented = {f for f, _ in decl.fields} | {v for v, _ in decl.variants or []}, set()
            for impl in impls:
                args = [a.name for a in impl.target.args]
                if (len(args) != len(decl.tparams) or sorted(args) != sorted(impl.tparams)
                        or len(set(args)) != len(args)):
                    err(f"write it like 'impl<T> {decl.name}<T>' with one parametew per stwuct parametew", impl)
                for m in impl.methods:
                    if m.name in seen:
                        err(f"'{name}' awready has a membew named '{m.name}'", m)
                    seen.add(m.name)
                if impl.trait:
                    impl.trait_key = trait = canon(impl, impl.trait)
                    if trait not in self.traits:
                        err(f"no dyn named '{impl.trait}'", impl)
                    if trait in implemented:
                        err(f"'{impl.trait}' is implemented twice", impl)
                    implemented.add(trait)
                    if any(m.tparams or any(p.type and p.type.name in INFERRED for p in m.params)
                           for m in impl.methods):
                        err("dyn methods can't be genewic", impl)
                    wanted = {m.name for m in self.traits[trait].methods}
                    got = {m.name for m in impl.methods}
                    if wanted != got:
                        err(f"impl of '{impl.trait}' must define exactly: {', '.join(sorted(wanted))}", impl)

    # ================================================== types
    def resolve(self, node, env, allow_void=False):
        name, args = node.name, node.args

        def sub():
            return tuple(self.resolve(a, env) for a in args)

        def arity(n):
            if len(args) != n:
                err(f"'{name}' takes {n} type parametew(s)", node)

        if name == "None":
            if not allow_void:
                err("'NYone' is only a type as a retuwn type; use 'T?' for nyuwwable values", node)
            return VOID
        if name == "?":
            inner = sub()[0]
            return inner if inner.name == "opt" else Type("opt", (inner,))
        if name == "[]":
            return Type("arr", sub(), node.size)
        if name == "()":
            return Type("tup", sub())
        if name == "dyn":
            trait = canon(node, node.trait)
            if trait not in self.traits:
                err(f"no dyn named '{node.trait}'", node)
            return Type("dyn", (), trait)
        if name == "fn":
            params = tuple(self.resolve(a, env) for a in args[:-1])
            return Type("fn", params + (self.resolve(args[-1], env, allow_void=True),))
        if name in env:
            arity(0)
            return env[name]
        if name in ALIAS_TYPES:
            arity(0)
            return ALIAS_TYPES[name]
        if INT_RE.match(name) or name in ("boow", "str", "f32", "f64", "Any"):
            arity(0)
            return Type(name)
        if name == "List":
            arity(1)
            return Type("list", sub())
        if name == "HashMap":
            arity(2)
            key, val = sub()
            if not (is_int(key) or key in (STW, BOOW)):
                err("HashMap keys must be integews, str or boow", node)
            return Type("map", (key, val))
        if name == "Result":
            arity(2)
            return Type("resuwt", sub())
        if name == "Weak":
            arity(1)
            inner = sub()[0]
            if inner.name not in ("struct", "dyn", "list", "arr", "map"):
                err(f"Weak<T> needs a refewence type, not {inner}", node)
            return Type("weak", (inner,))
        key = canon(node, name)
        if key in self.structs:
            arity(len(self.structs[key].tparams))
            return self.struct_type(key, sub(), node)
        if name in INFERRED:
            err(f"'{name}' only wowks for vawiables and parametews", node)
        err(f"unknown type '{name}'", node)

    def struct_type(self, name, targs, node):
        t = Type("struct", targs, name)
        if t in self.struct_insts:
            return t
        if len(self.struct_insts) >= LIMIT:
            err("too many genewic instantiations (is a type recuwsing forevew?)", node)
        decl = self.structs[name]
        info = self.struct_insts[t] = Struct(t, self.fresh("S_" + name), decl)
        if decl.variants is not None:
            info.variants = {}
        env = dict(zip(decl.tparams, targs))
        env["Sewf"] = t
        for fname, ftype in decl.fields:
            if fname in info.fields:
                err(f"fiewd '{fname}' is defined twice", decl)
            info.fields[fname] = self.resolve(ftype, env)
        for vname, vtypes in decl.variants or []:
            if vname in info.variants:
                err(f"vawiant '{vname}' is defined twice", decl)
            info.variants[vname] = [self.resolve(x, env) for x in vtypes]
        for impl in self.impls.get(name, []):
            ienv = {a.name: targ for a, targ in zip(impl.target.args, targs)}
            ienv["Sewf"] = t
            if impl.trait:
                info.traits.append(impl.trait_key)
            for m in impl.methods:
                info.methods[m.name] = (m, ienv)
                if not m.tparams:
                    self.pending.append((t, m.name))
        return t

    def cpp(self, t):
        n = t.name
        if is_int(t):
            bits = n[1:]
            if bits == "128":
                return ("unsigned " if n[0] == "u" else "") + "__int128"
            return f"{'u' if n[0] == 'u' else ''}int{bits}_t"
        simple = {"f32": "float", "f64": "double", "boow": "bool", "str": "std::string",
                  "void": "void", "Any": "rawr::Any"}
        if n in simple:
            return simple[n]
        a = [self.cpp(x) for x in t.args]
        if n == "tup":
            return f"std::tuple<{', '.join(a)}>"
        if n == "opt":
            return f"rawr::Opt<{a[0]}>"
        if n == "fn":
            return f"std::function<{a[-1]}({', '.join(a[:-1])})>"
        if n == "weak":
            inner = self.cpp(t.args[0])  # rawr::Rc<X>
            return "rawr::Weak<" + inner[len("rawr::Rc<"):-1] + ">"
        if n == "resuwt":
            return f"rawr::Res<{a[0]}, {a[1]}>"
        if n in ("list", "arr", "map"):
            return f"rawr::Rc<{self.container(t)}>"
        if n == "struct":
            return f"rawr::Rc<{self.struct_insts[t].cname}>"
        if n == "dyn":
            return f"rawr::Rc<I_{mangle(t.extra)}>"
        raise RawrError(f"cannot use type {t} here")

    def container(self, t):
        a = [self.cpp(x) for x in t.args]
        if t.name == "map":
            return f"rawr::Map<{a[0]}, {a[1]}>"
        return f"rawr::List<{a[0]}{f', {t.extra}' if t.name == 'arr' else ''}>"

    def coerce(self, t, v, want, node):
        """Implicit conversions: T -> T?, T -> Any, stwuct -> dyn."""
        if t == want:
            return v
        if t == VOID:
            err("this expwession has no vawue", node)
        if want.name == "weak" and t == NULL:
            return f"{self.cpp(want)}()"
        if want.name == "opt":
            if t == NULL:
                return f"{self.cpp(want)}()"
            return f"{self.cpp(want)}::some({self.coerce(t, v, want.args[0], node)})"
        if want == ANY and t != NULL:
            return f"rawr::to_any<{self.cpp(t)}>({v})"
        if want.name == "dyn" and t.name == "struct" and want.extra in self.struct_insts[t].traits:
            return f"{self.cpp(want)}(static_cast<I_{mangle(want.extra)}*>({v}.p))"
        err(f"type mismatch: expected {want}, found {t}", node)

    def value(self, node, want):
        t, v = self.expr(node, want)
        return self.coerce(t, v, want, node)

    def cond(self, node):
        t, v = self.expr(node, BOOW)
        if t != BOOW:
            err(f"condition must be boow, found {t}", node)
        return v

    # ================================================== generics
    def unify(self, tnode, t, env, tparams):
        """Bind type parameters by matching a written type against a concrete one."""
        name = tnode.name
        if name in tparams:
            if name not in env and t not in (NULL, VOID):
                env[name] = t
            return
        if name == "?":
            self.unify(tnode.args[0], t.args[0] if t.name == "opt" else t, env, tparams)
            return
        kind = {"List": "list", "[]": "arr", "HashMap": "map", "Result": "resuwt",
                "Weak": "weak", "fn": "fn", "()": "tup"}.get(name)
        if t.name == kind or (t.name == "struct" and t.extra == canon(tnode, name)):
            for a, x in zip(tnode.args, t.args):
                self.unify(a, x, env, tparams)

    def mentions(self, tnode, names):
        return tnode.name in names or any(self.mentions(a, names) for a in tnode.args)

    def infer(self, pairs, env, tparams):
        """pairs: [(type node, expr node)]. Returns [(type, value)] and fills env.
        Literals go last so that they adapt to the other arguments."""
        def literal(e):
            return e.kind in ("Int", "Float") or (e.kind == "Unary" and literal(e.value))

        def order(i):  # closures last: their parameter types come from the others
            e = pairs[i][1]
            return 2 if e.kind == "Lambda" else 1 if literal(e) else 0

        results = [None] * len(pairs)
        for i in sorted(range(len(pairs)), key=order):
            tnode, e = pairs[i]
            unbound = [p for p in tparams if p not in env]
            if self.mentions(tnode, unbound):
                if e.kind == "Lambda" and tnode.name == "fn" and len(tnode.args) == len(e.params) + 1:
                    hints = [None if self.mentions(a, unbound) else self.resolve(a, env, allow_void=True)
                             for a in tnode.args]
                    t, v = self.closure(e, hints[:-1], hints[-1])
                else:
                    t, v = self.expr(e, None)
                self.unify(tnode, t, env, tparams)
                if not self.mentions(tnode, [p for p in tparams if p not in env]):
                    want = self.resolve(tnode, env)
                    t, v = want, self.coerce(t, v, want, e)
            else:
                want = self.resolve(tnode, env)
                t, v = want, self.value(e, want)
            results[i] = (t, v)
        return results

    def instantiate(self, fn, env, cbase, key, node=None):
        """Resolve a concrete function signature and queue its body."""
        if key in self.fn_insts:
            if self.fn_insts[key][2] is None:
                err(f"'{fn.name}' calls itself befowe its retuwn type is known, write '-> Type'", node or fn)
            return self.fn_insts[key]
        if len(self.fn_insts) >= LIMIT:
            err("too many genewic instantiations", node or fn)
        params = []
        for p in fn.params:
            if p.name == "sewf":
                if "Sewf" not in env or p is not fn.params[0]:
                    err("'sewf' must be the first parametew of a method", p)
                params.append(env["Sewf"])
            else:
                params.append(self.resolve(p.type, env))
        if fn.ret is None and gives_value(fn.body):  # compile it nyow to find out
            cname = self.fresh(cbase)
            self.fn_insts[key] = (cname, params, None)
            outer = getattr(self, "ctx", None), getattr(self, "hoisted", [])
            found = VOID
            try:
                found = self.function_body(fn, env, (cname, params, None))
            finally:
                self.ctx, self.hoisted = outer
                sig = self.fn_insts[key] = (cname, params, found)
            if found == VOID and self.problems:
                raise Cascade
            return sig
        ret = self.resolve(fn.ret, env, allow_void=True) if fn.ret else VOID
        sig = self.fn_insts[key] = (self.fresh(cbase), params, ret)
        self.jobs.append((fn, env, sig))
        return sig

    def generic_params(self, fn):
        """`x: auto` parameters are hidden type parameters."""
        tparams = list(fn.tparams)
        for i, p in enumerate(fn.params):
            if p.type is not None and p.type.name in INFERRED:
                p.type = Node("Type", p.pos, name=f"__auto{i}", args=[])
            if p.type is not None and p.type.name == f"__auto{i}":
                tparams.append(p.type.name)
        return tparams

    def call(self, fn, env, cbase, keybase, args, node, expected, receiver=None):
        tparams = self.generic_params(fn)
        params = fn.params[1:] if receiver else fn.params
        if receiver is None and params and params[0].name == "sewf":
            err(f"'{fn.name}' is a method, call it on a vawue", node)
        if len(args) != len(params):
            err(f"'{fn.name}' takes {len(params)} awgument(s), got {len(args)}", node)
        env = dict(env)
        for name in tparams:
            env.pop(name, None)
        results = self.infer([(p.type, a) for p, a in zip(params, args)], env, tparams)
        if expected is not None and fn.ret is not None:
            self.unify(fn.ret, expected, env, tparams)
        missing = [p for p in tparams if p not in env]
        if missing:
            err(f"can't infew type parametew '{missing[0]}' of '{fn.name}'", node)
        key = keybase + tuple(env[p] for p in tparams)
        cname, ptypes, ret = self.instantiate(fn, env, cbase, key, node)
        values = [receiver] if receiver else []
        for (t, v), want, a in zip(results, ptypes[len(values):], args):
            values.append(self.coerce(t, v, want, a))
        return self.result(ret, f"{cname}({', '.join(values)})")

    def result(self, t, code):
        if t == VOID:
            self.emit(code + ";")
            return VOID, ""
        return t, self.tmp(t, code)

    def method_sig(self, info, name):
        if name not in info.sigs:
            fn, env = info.methods[name]
            sig = self.instantiate(fn, env, f"f_{info.type.extra}_{name}", ("m", info.type, name))
            info.sigs[name] = sig
            for trait in info.traits:
                if name in self.trait_sig(trait):
                    params, ret = self.trait_sig(trait)[name]
                    if not fn.params or fn.params[0].name != "sewf" or sig[1][1:] != params or sig[2] != ret:
                        err(f"signatuwe of '{name}' does not match dyn {trait}", fn)
        return info.sigs[name]

    def trait_sig(self, name):
        if name not in self.trait_sigs:
            sigs = self.trait_sigs[name] = {}
            for m in self.traits[name].methods:
                if m.tparams or not m.params or m.params[0].name != "sewf":
                    err("dyn methods take 'sewf' fiwst and can't be genewic", m)
                params = [self.resolve(p.type, {}) for p in m.params[1:]]
                sigs[m.name] = (params, self.resolve(m.ret, {}, allow_void=True) if m.ret else VOID)
        return self.trait_sigs[name]

    # ================================================== variables
    def lookup(self, name, node):
        for scope in reversed(self.ctx.scopes):
            if name in scope:
                return scope[name], False
        key = canon(node, name)
        if key in self.globals:
            return self.globals[key], True
        if name in self.poisoned:
            raise Cascade
        written = node.mod.source.split("\n")[node.pos[0] - 1][node.pos[1] - 1:]
        lost = STUTTERED.match(written)
        hint = f" (a stwing needs its '~': {lost.group()}~)" if lost else self.hint(name, node)
        err(f"unknown vawiable '{name}'{hint}", node)

    def hint(self, name, node):
        module = std_exports().get(name)
        if not module or node.mod.trusted:
            return ""
        return f" (impowt it: fwom n-{module}~ impowt {name} :3)"

    def builtin_name(self, func):
        """The built-in that `func` means here, or None."""
        mod, name = func.mod, func.name
        if "." in name:
            alias, rest = name.split(".", 1)
            return mod.imports[alias].natives.get(rest)
        if name in PRELUDE or (mod.trusted and name in BUILTINS):
            return name
        if name in mod.natives:
            return mod.natives[name]
        if name in BUILTINS:
            err(f"'{name}' is nyot impowted{self.hint(name, func)}", func)
        return None

    def recoverably(self, work):
        """Run `work`; on a mistake, remember it and carry on."""
        try:
            work()
        except Cascade:
            pass
        except RawrError as e:
            self.problems.append(e)
            if len(self.problems) >= ERROR_LIMIT:
                raise bundle(self.problems) from None

    def exists(self, name, node):
        return any(name in s for s in self.ctx.scopes) or canon(node, name) in self.globals

    def check_name(self, name, node):
        if "." in name:
            err(f"unknown vawiable '{name}'", node)
        key = canon(node, name)
        if name in BUILTINS or key in self.fns or key in self.structs or name == "sewf" \
                or name in node.mod.imports:
            err(f"'{name}' is awready taken", node)

    def declare(self, name, t, value, node, hoist=True):
        scope = self.ctx.scopes[-1] if self.ctx.scopes else None
        key = name if scope is not None else canon(node, name)
        if key in (self.globals if scope is None else scope):
            err(f"'{name}' is awready declawed here", node)
        self.check_name(name, node)
        if t in (VOID, NULL):
            err("can't infew a type fow this, write one like 'x: i32? = None :3'", node)
        cname = self.fresh("v_" + name)
        c = self.cpp(t)
        if scope is None:  # top level: a globaw
            self.globals[key] = (t, cname)
            self.out_globals.append(f"static {c} {cname};")
            self.emit(f"{cname} = {value};")
            return
        if name in self.ctx.boxed:
            scope[name] = (t, f"{cname}->v")
            c, value = f"rawr::Rc<rawr::Cell<{c}>>", f"rawr::cell<{c}>({value})"
        else:
            scope[name] = (t, cname)
        if hoist:
            self.hoisted.append(f"{c} {cname}{{}};")
            self.emit(f"{cname} = {value};")
        else:
            self.emit(f"{c} {cname} = {value};")

    # ================================================== statements
    def block(self, stmts, names=None):
        self.ctx.scopes.append({})
        for name, t, value, node in names or []:
            self.declare(name, t, value, node, hoist=False)
        for s in stmts:
            self.stmt(s)
        self.ctx.scopes.pop()

    def mark(self, node):
        """Remember the line, for panics."""
        if not node.mod.trusted:
            name = os.path.basename(node.mod.path) if node.mod.path else "wine"
            self.emit(f"rawr::here() = {cliteral(f'{name}:{node.pos[0]}')};")

    def stmt(self, s):
        """Each statement gets its own C++ scope, so temporaries drop their
        references right away. Variables it declares are hoisted out of it."""
        outer, self.hoisted = getattr(self, "hoisted", []), []
        ctx, start = self.ctx, len(self.ctx.lines)
        depth, loops = len(ctx.scopes), ctx.loops

        if not s.mod.trusted:  # panics in the stdlib blame the line that called it
            self.mark(s)

        def work():
            try:
                getattr(self, "s_" + s.kind)(s)
            except (RawrError, Cascade):
                self.ctx, ctx.loops = ctx, loops
                del ctx.scopes[depth:]
                if s.kind == "Declare":
                    self.poisoned.add(s.name)
                elif s.kind == "Assign" and s.target.kind == "Name":
                    self.poisoned.add(s.target.name)
                elif s.kind == "Multi":
                    self.poisoned.update(t.name for t in s.targets if t.kind == "Name")
                raise

        self.recoverably(work)
        ctx.lines[start:] = self.hoisted + ["{"] + ctx.lines[start:] + ["}"]
        self.hoisted = outer

    def s_Declare(self, s):
        if s.type is None or s.type.name in INFERRED:
            t, v = self.expr(s.value, None)
        else:
            t = self.resolve(s.type, self.ctx.env)
            v = self.value(s.value, t)
        self.declare(s.name, t, v, s)

    def s_Assign(self, s):
        target = s.target
        if target.kind == "Name":
            if not s.op and not self.exists(target.name, target):
                t, v = self.expr(s.value, None)
                return self.declare(target.name, t, v, s)
            (t, cname), is_global = self.lookup(target.name, target)
            if is_global and not self.ctx.top and target.name not in self.ctx.writable:
                err(f"write 'globaw {target.name} :3' befowe changing a globaw", s)
            self.emit(f"{cname} = {self.assigned(s, t, cname)};")
            return
        if target.kind == "Index" and not s.op:
            ot, ov = self.expr(target.value, None)
            if ot.name == "map":  # plain `m[k] = v` adds the key if it is new
                key = self.value(target.index, ot.args[0])
                self.emit(f"{ov}->init({key}, {self.value(s.value, ot.args[1])});")
                return
            t, place = self.place(target, (ot, ov))
        else:
            t, place = self.place(target)
        v = self.assigned(s, t, place)
        self.emit(f"{place} = {v};")

    def assigned(self, s, t, place):
        """The new value for `place`: the right side, or `old op right`."""
        if not s.op:
            return self.value(s.value, t)
        old = made("Value", s, type=t, code=self.tmp(t, place))
        return self.value(made("Binary", s, op=s.op, left=old, right=s.value), t)

    def s_Multi(self, s):
        """a, b = 1, 2 / a, b = 0 / code, ewwow = wead(path)"""
        def hint(target):
            if target.kind == "Name" and self.exists(target.name, target):
                return self.lookup(target.name, target)[0][0]
            return None

        def keep(t, v):
            if t in (VOID, NULL):
                return t, v
            return t, self.tmp(t, v)

        def assign(target, t, v):
            value = made("Value", s, type=t, code=v)
            self.s_Assign(made("Assign", s, target=target, value=value, op=None))

        if len(s.values) == len(s.targets):  # evewything on the right goes fiwst
            results = [keep(*self.expr(v, hint(t))) for t, v in zip(s.targets, s.values)]
        elif len(s.values) == 1:
            t, v = keep(*self.expr(s.values[0], hint(s.targets[0])))
            if t.name == "resuwt":
                if len(s.targets) != 2:
                    err("a Result spwits into exactly two: vawue, ewwow", s)
                value = self.tmp(t.args[0], f"{v}.is_ok ? {v}.v : {self.cpp(t.args[0])}()")
                wrong = Type("opt", (t.args[1],))
                error = self.tmp(wrong, f"{v}.is_ok ? {self.cpp(wrong)}() : {self.cpp(wrong)}::some({v}.e)")
                results = [(t.args[0], value), (wrong, error)]
            elif t.name == "tup":
                if len(t.args) != len(s.targets):
                    err(f"{len(s.targets)} nyames but the tupwe howds {len(t.args)}", s)
                results = [(a, self.tmp(a, f"std::get<{i}>({v})")) for i, a in enumerate(t.args)]
            else:
                results = [(t, v)] * len(s.targets)
        else:
            err(f"{len(s.targets)} nyames but {len(s.values)} vawues", s)
        for target, (t, v) in zip(s.targets, results):
            assign(target, t, v)

    def e_Value(self, node, expected):
        return node.type, node.code

    def e_Ternary(self, node, expected):
        cond = self.cond(node.cond)

        def branch(e, hint):
            start = len(self.ctx.lines)
            t, v = self.expr(e, hint)
            lines, self.ctx.lines[start:] = self.ctx.lines[start:], []
            return t, v, lines

        t1, v1, lines1 = branch(node.then, expected)
        t2, v2, lines2 = branch(node.other, expected or (None if t1 == NULL else t1))

        def optional(t):
            return t if t.name in ("opt", "void") or t == NULL else Type("opt", (t,))

        if expected is not None:
            t = expected
        elif t1 == NULL:
            t = optional(t2)
        elif t2 == NULL or (t2.name == "opt" and t2.args[0] == t1):
            t = optional(t1)
        else:
            t = t1
        if t in (VOID, NULL):
            err("can't infew the type of this if expwession", node)
        c1, c2 = self.coerce(t1, v1, t, node.then), self.coerce(t2, v2, t, node.other)
        out = self.fresh()
        self.emit(f"{self.cpp(t)} {out}{{}};")
        self.emit(f"if ({cond}) {{")
        self.ctx.lines += lines1
        self.emit(f"{out} = {c1};")
        self.emit("} else {")
        self.ctx.lines += lines2
        self.emit(f"{out} = {c2};")
        self.emit("}")
        return t, out

    def e_Coalesce(self, node, expected):
        hint = expected
        if hint is not None and hint.name != "opt":
            hint = Type("opt", (hint,))
        t, v = self.expr(node.value, hint if node.value.kind != "Call" else None)
        if t.name != "opt":
            err(f"'??' needs a T? on the left, {t} is nyever NYone", node)
        start = len(self.ctx.lines)
        ot, ov = self.expr(node.other, t.args[0])
        lines, self.ctx.lines[start:] = self.ctx.lines[start:], []
        out_type = t if ot.name == "opt" or ot == NULL else t.args[0]
        code = self.coerce(ot, ov, out_type, node.other)
        out = self.fresh()
        self.emit(f"{self.cpp(out_type)} {out}{{}};")
        self.emit(f"if ({v}.has) {{ {out} = {v if out_type == t else v + '.v'}; }} else {{")
        self.ctx.lines += lines
        self.emit(f"{out} = {code};")
        self.emit("}")
        return out_type, out

    def place(self, node, container=None):
        """An assignable field or element. Evaluates the container first. The
        element is looked up again when used, in case the container grew or shrank."""
        ot, ov = container or self.expr(node.value, None)
        if ot.name == "tup":
            err("a tupwe can't be changed, make a nyew one", node)
        if node.kind == "Field":
            if ot.name != "struct" or node.name not in self.struct_insts[ot].fields:
                err(f"{ot} has no fiewd '{node.name}'", node)
            return self.struct_insts[ot].fields[node.name], f"{ov}->m_{node.name}"
        if ot.name in ("list", "arr"):
            it, iv = self.expr(node.index, I32)
            if not is_int(it):
                err("index must be an integew", node.index)
            i = self.tmp(it, iv)
            self.emit(f"(void){ov}->at({i});")
            return ot.args[0], f"{ov}->items[{ov}->at({i})]"
        if ot.name == "map":
            key = self.value(node.index, ot.args[0])
            self.emit(f"(void){ov}->at({key});")
            return ot.args[1], f"{ov}->vals[{ov}->at({key})]"
        err(f"{ot} can't be indexed", node)

    def s_ExprStmt(self, s):
        t, v = self.expr(s.expr, None)
        if t != VOID:
            if t.name == "resuwt":
                err("this Result is ignowed; match it, use '?', or assign it", s)
            self.emit(f"(void){v};")

    def s_Return(self, s):
        if self.ctx.top:
            err("'retuwn' outside of a function", s)
        if self.ctx.ret is None:  # a closure without a written retuwn type
            if s.value is None:
                self.ctx.ret = VOID
            else:
                self.ctx.ret, v = self.expr(s.value, None)
                if self.ctx.ret in (VOID, NULL):
                    err("can't infew the retuwn type, write 'fn(...) -> Type'", s)
                self.emit(f"return {v};")
                return
        if s.value is None:
            if self.ctx.ret != VOID:
                err(f"this function must retuwn {self.ctx.ret}", s)
            self.emit("return;")
            return
        if self.ctx.ret == VOID:
            err("this function has no retuwn type", s)
        self.emit(f"return {self.value(s.value, self.ctx.ret)};")

    def s_Global(self, s):
        for name in s.names:
            if canon(s, name) not in self.globals:
                err(f"no globaw named '{name}'", s)
            if name in self.ctx.scopes[-1] and not self.ctx.top:
                err(f"'{name}' is awready a local vawiable", s)
            self.ctx.writable.add(name)

    def s_Pass(self, s):
        pass

    def s_Bweak(self, s):
        if not self.ctx.loops:
            err("'bweak' outside of a loop", s)
        self.emit("break;")

    def s_Continyue(self, s):
        if not self.ctx.loops:
            err("'continyue' outside of a loop", s)
        self.emit("continue;")

    def s_Assert(self, s):
        self.emit(f"if (!{self.cond(s.cond)}) {{")
        msg = self.value(s.msg, STW) if s.msg else cstring(f"assewtion faiwed on wine {s.pos[0]}")
        self.emit(f"rawr::panic({msg});")
        self.emit("}")

    def s_Block(self, s):
        self.emit("{")
        self.block(s.body)
        self.emit("}")

    def s_If(self, s):
        for cond, body in s.arms:
            self.emit("{")
            self.mark(cond)
            self.emit(f"if ({self.cond(cond)}) {{")
            self.block(body)
            self.emit("} else {")
        if s.other:
            self.block(s.other)
        self.emit("}}" * len(s.arms))

    def s_While(self, s):
        self.emit("while (true) {")
        self.mark(s.cond)
        self.emit(f"if (!{self.cond(s.cond)}) break;")
        self.ctx.loops += 1
        self.block(s.body)
        self.ctx.loops -= 1
        self.emit("}")

    def s_For(self, s):
        it, names = s.iter, s.vars
        self.emit("{")
        loop = None
        if it.kind == "Call" and it.func.kind == "Name" and not self.exists(it.func.name, it.func):
            loop = self.builtin_name(it.func)

        def takes(n, what):
            if len(names) != n:
                err(f"{what} gives {n} nyame(s) pew tuwn, you wrote {len(names)}", s)

        def bind(var, t, v, counter=False):
            """(name, type, value, node), honouring a written type."""
            if var.type is not None and var.type.name not in INFERRED:
                want = self.resolve(var.type, self.ctx.env)
                if counter and is_int(want):
                    t, v = want, f"rawr::cast<{self.cpp(want)}>({v})"
                elif want != t:
                    err(f"type mismatch: '{var.name}' is {t} hewe, nyot {want}", var)
            return var.name, t, v, var

        if loop == "range":
            takes(1, "range")
            if not 1 <= len(it.args) <= 3:
                err("range takes 1 to 3 awguments", it)
            tnode = Node("Type", it.pos, name="T", args=[])
            env = {}
            written = names[0].type
            if written is not None and written.name not in INFERRED:
                env["T"] = self.resolve(written, self.ctx.env)
            results = self.infer([(tnode, a) for a in it.args], env, ["T"])
            t = env.get("T")
            if t is None or not is_int(t):
                err("range needs integews", it)
            vals = [v for _, v in results]
            start, stop = (("0", vals[0]) if len(vals) == 1 else (vals[0], vals[1]))
            step = vals[2] if len(vals) == 3 else "1"
            c = self.cpp(t)
            i, e, d = self.fresh("i"), self.fresh("e"), self.fresh("d")
            self.emit(f"{c} {i} = {start}, {e} = {stop}, {d} = {step};")
            self.emit(f'if ({d} == 0) rawr::panic("range step is zewo");')
            self.emit(f"for (; rawr::is_neg({d}) ? {i} > {e} : {i} < {e}; "
                      f"__builtin_add_overflow({i}, {d}, &{i}) ? (void)({i} = {e}) : (void)0) {{")
            bound = [bind(names[0], t, i)]
        else:
            if loop == "enumewate":
                takes(2, "enumewate")
                if len(it.args) != 1:
                    err("'enumewate' takes 1 awgument(s)", it)
                it = it.args[0]
            ct, cv = self.expr(it, None)
            if ct == STW:
                ct, cv = STRINGS, self.tmp(STRINGS, f"rawr::chars({cv})")
            if ct.name not in ("list", "arr", "map"):
                err(f"can't itewate ovew {ct}", it)
            pairs = ct.name == "map" and loop is None and len(names) == 2
            tupled = loop is None and not pairs and len(names) > 1 and ct.args[0].name == "tup"
            if tupled:
                takes(len(ct.args[0].args), "each tupwe")
            elif loop != "enumewate" and not pairs:
                takes(1, "this loop")
            field = "keys" if ct.name == "map" else "items"
            k = self.fresh("k")
            self.emit(f"for (std::size_t {k} = 0; {k} < {cv}->{field}.size(); ++{k}) {{")
            item = f"{cv}->{field}[{k}]"
            if loop == "enumewate":
                bound = [bind(names[0], I32, f"rawr::cast<int32_t>({k})", True), bind(names[1], ct.args[0], item)]
            elif pairs:
                bound = [bind(names[0], ct.args[0], item), bind(names[1], ct.args[1], f"{cv}->vals[{k}]")]
            elif tupled:
                bound = [bind(var, a, f"std::get<{i}>({item})")
                         for i, (var, a) in enumerate(zip(names, ct.args[0].args))]
            else:
                bound = [bind(names[0], ct.args[0], item)]
        self.ctx.loops += 1
        self.block(s.body, bound)
        self.ctx.loops -= 1
        self.emit("}}")

    def s_Match(self, s):
        self.emit("{")
        t, v = self.expr(s.subject, None)
        if t in (VOID, NULL):
            err("nothing to match on", s)
        done = self.fresh("done")
        self.emit(f"bool {done} = false;")
        rows = []  # what the awms without an `if` covew
        for p, guard, body in s.arms:
            if self.missing(rows, [t]) is None:
                err("this case can never be reached", p)
            binds = []
            cond, shape = self.match_pattern(p, t, v, binds, top=True)
            self.emit(f"if (!{done} && {cond}) {{")
            depth = len(self.ctx.scopes)
            self.ctx.scopes.append({})
            for name, bt, value, node in binds:
                self.declare(name, bt, value, node, hoist=False)
            if guard is None:
                rows.append([shape])
            else:
                self.emit(f"if ({self.cond(guard)}) {{")
            self.emit(f"{done} = true;")
            self.block(body)
            if guard is not None:
                self.emit("}")
            del self.ctx.scopes[depth:]
            self.emit("}")
        left = self.missing(rows, [t])
        if left is not None:
            example = "" if left[0] == "_" else f" (what about {left[0]}?)"
            err(f"match does not covew evewy case{example}, add 'case _ => ...'", s)
        self.emit("}")

    def match_pattern(self, p, t, v, binds, top=False):
        """(C++ condition, shape). The shape is ("_",), ("c", tag, [shapes]),
        ("or", [shapes]) or ("some",) fow a test that covews nyothing completely."""
        if p.kind == "PWild":
            return "true", ("_",)
        if p.kind == "POr":
            before = len(binds)
            parts = [self.match_pattern(x, t, v, binds, top) for x in p.items]
            if len(binds) != before:
                err("alternatives with '|' can't nyame vawues, use _", p)
            return "(" + " || ".join(c for c, _ in parts) + ")", ("or", [x for _, x in parts])
        if p.kind == "PNone":
            if t.name != "opt":
                err(f"{t} is never NYone", p)
            return f"(!{v}.has)", ("c", "NYone", [])
        if p.kind == "PTuple":
            if t.name != "tup" or len(t.args) != len(p.items):
                err(f"this pattewn has {len(p.items)} items, {t} does nyot", p)
            parts = [self.match_pattern(x, a, f"std::get<{i}>({v})", binds)
                     for i, (x, a) in enumerate(zip(p.items, t.args))]
            return "(" + " && ".join(c for c, _ in parts) + ")", ("c", "()", [x for _, x in parts])
        if p.kind == "PType":
            want = self.resolve(p.type, self.ctx.env)
            if want == t:
                binds.append((p.bind, t, v, p))
                return "true", ("_",)
            cond, value = self.type_test(t, v, want, p)
            binds.append((p.bind, want, value, p))
            return cond, ("some",)
        if p.kind == "PCtor":
            return self.match_name(p, t, v, binds, top)

        # literaws and ranges also look inside a T?
        if t.name == "opt":
            cond, shape = self.match_pattern(p, t.args[0], f"{v}.v", binds)
            return f"({v}.has && {cond})", ("c", "Some", [shape])
        if not (is_num(t) or t in (STW, BOOW)):
            err(f"can't match a literaw against {t}", p)

        def literal(e):
            inner = e.value if e.kind == "Unary" and e.op == "minus" else e
            if inner.kind not in ("Int", "Float", "Str", "Bool"):
                err("case pattewns must be literaws", p)
            return self.value(e, t), (-inner.value if inner is not e else inner.value)

        if p.kind == "PRange":
            (low, a), (high, b) = literal(p.low), literal(p.high)
            if t == BOOW or (t == STW and (len(a) != 1 or len(b) != 1)):
                err("a range goes between two nyumbews ow two single chawacters", p)
            if a > b:
                err("this range is backwawds, so it matches nyothing", p)
            single = f"rawr::len({v}) == 1 && " if t == STW else ""
            return f"({single}{v} >= {low} && {v} <= {high})", ("some",)
        code, value = literal(p.value)
        shape = ("c", "Twue" if value else "Fawse", []) if t == BOOW else ("some",)
        return f"({v} == {code})", shape

    def match_name(self, p, t, v, binds, top):
        """`name` or `name(...)`: a vawiant, Some/Ok/Err, or a new vawiable."""
        qualifier, _, last = p.name.rpartition(".")
        args = p.args

        def inside(tag, types, values, test):
            if args is None or len(args) != len(types):
                err(f"'{tag}' howds {len(types)} vawue(s), write {tag}"
                    + (f"({', '.join('_' * len(types))})" if types else ""), p)
            parts = [self.match_pattern(x, a, value, binds) for x, a, value in zip(args, types, values)]
            return "(" + " && ".join([test] + [c for c, _ in parts]) + ")", ("c", tag, [x for _, x in parts])

        info = self.struct_insts[t] if t.name == "struct" else None
        if info is not None and info.variants is not None and last in info.variants:
            if qualifier and canon(p, qualifier) != t.extra:
                err(f"'{p.name}' is nyot a vawiant of {t}", p)
            tag = list(info.variants).index(last)
            types = info.variants[last]
            if not types and args is None:
                return f"({v}->tag == {tag})", ("c", last, [])
            return inside(last, types, [f"{v}->v{tag}_{i}" for i in range(len(types))], f"{v}->tag == {tag}")
        if args is not None and p.name == "Some":
            if t.name != "opt":
                err("'Some' only matches T?", p)
            return inside("Some", [t.args[0]], [f"{v}.v"], f"{v}.has")
        if args is not None and p.name in ("Ok", "Err"):
            if t.name != "resuwt":
                err("'Ok' and 'Err' only match Result", p)
            ok = p.name == "Ok"
            return inside(p.name, [t.args[0 if ok else 1]], [f"{v}.{'v' if ok else 'e'}"],
                          f"{v}.is_ok" if ok else f"!{v}.is_ok")
        if args is None and not qualifier and not top:
            binds.append((p.name, t, v, p))
            return "true", ("_",)
        if info is not None and info.variants is not None:
            err(f"{t} has no vawiant '{last}' (it has {', '.join(info.variants)})", p)
        err(f"'{p.name}' is nyot a pattewn fow {t}; to catch evewything wwite '_'", p)

    def signature_of(self, t):
        """Every shape a `t` can have, if there is a short list of them."""
        if t == BOOW:
            return [("Twue", []), ("Fawse", [])]
        if t.name == "opt":
            return [("NYone", []), ("Some", [t.args[0]])]
        if t.name == "resuwt":
            return [("Ok", [t.args[0]]), ("Err", [t.args[1]])]
        if t.name == "tup":
            return [("()", list(t.args))]
        if t.name == "struct" and self.struct_insts[t].variants is not None:
            return list(self.struct_insts[t].variants.items())
        return None

    def missing(self, rows, types):
        """A vawue no row matches, written as patterns, ow None if all are covewed."""
        if not types:
            return None if rows else []
        expanded, todo = [], list(rows)
        while todo:
            row = todo.pop()
            if row[0][0] == "or":
                todo += [[x] + row[1:] for x in row[0][1]]
            else:
                expanded.append(row)
        first, rest = types[0], types[1:]
        shapes = self.signature_of(first)
        heads = {row[0][1] for row in expanded if row[0][0] == "c"}
        if shapes and heads >= {tag for tag, _ in shapes}:
            for tag, inner in shapes:
                narrowed = [(row[0][2] if row[0][0] == "c" else [("_",)] * len(inner)) + row[1:]
                            for row in expanded
                            if row[0][0] == "_" or (row[0][0] == "c" and row[0][1] == tag)]
                found = self.missing(narrowed, inner + rest)
                if found is not None:
                    return [self.written(tag, found[:len(inner)])] + found[len(inner):]
            return None
        found = self.missing([row[1:] for row in expanded if row[0][0] == "_"], rest)
        if found is None:
            return None
        absent = [(tag, inner) for tag, inner in shapes or [] if tag not in heads]
        if not heads or not absent:
            return ["_"] + found
        tag, inner = absent[0]
        return [self.written(tag, ["_"] * len(inner))] + found

    def written(self, tag, items):
        if tag == "()":
            return f"({', '.join(items)})"
        return f"{tag}({', '.join(items)})" if items else tag

    def type_test(self, t, v, want, node):
        """Returns (condition, converted value) for `is` and `case x: T`."""
        c = self.cpp(want)
        if t == ANY:
            return f"rawr::any_is<{c}>({v})", f"rawr::any_get<{c}>({v})"
        if t.name == "dyn" and want.name == "struct" and t.extra in self.struct_insts[want].traits:
            s = self.struct_insts[want].cname
            return (f"(dynamic_cast<{s}*>({v}.p) != nullptr)",
                    f"{c}(dynamic_cast<{s}*>({v}.p))")
        err(f"can't test whethew {t} is {want}", node)

    def returns(self, stmts):
        def breaks(body):
            for s in body:
                if s.kind == "Bweak":
                    return True
                if s.kind == "Block" and breaks(s.body):
                    return True
                if s.kind == "If" and (any(breaks(b) for _, b in s.arms) or breaks(s.other or [])):
                    return True
                if s.kind == "Match" and any(breaks(b) for *_, b in s.arms):
                    return True
            return False

        for s in stmts:
            if s.kind == "Return":
                return True
            if s.kind == "ExprStmt" and s.expr.kind == "Call" and s.expr.func.kind == "Name" \
                    and s.expr.func.name == "panic":
                return True
            if s.kind == "Block" and self.returns(s.body):
                return True
            if s.kind == "If" and s.other is not None and self.returns(s.other) \
                    and all(self.returns(b) for _, b in s.arms):
                return True
            if s.kind == "Match" and all(self.returns(b) for *_, b in s.arms):
                return True
            if s.kind == "While" and s.cond.kind == "Bool" and s.cond.value and not breaks(s.body):
                return True
        return False

    # ================================================== expressions
    def expr(self, node, expected):
        return getattr(self, "e_" + node.kind)(node, expected)

    def e_Int(self, node, expected, value=None):
        value = node.value if value is None else value
        t = expected
        while t is not None and t.name == "opt":
            t = t.args[0]
        if t is None or not is_num(t):
            t = I32
        if is_float(t):
            return t, f"static_cast<{self.cpp(t)}>({float(value)!r})"
        lo, hi = int_range(t)
        if not lo <= value <= hi:
            err(f"{value} does not fit in {t}", node)
        raw = value & (2 ** 128 - 1)
        high, low = raw >> 64, raw & (2 ** 64 - 1)
        if t.name.endswith("128"):
            code = f"((static_cast<unsigned __int128>({high}ULL) << 64) | {low}ULL)"
        else:
            code = f"{low}ULL"
        return t, f"static_cast<{self.cpp(t)}>({code})"

    def e_Float(self, node, expected, sign=1):
        t = expected
        while t is not None and t.name == "opt":
            t = t.args[0]
        if t is None or not is_float(t):
            t = F64
        value = sign * node.value
        if value in (float("inf"), float("-inf")):
            err("nyumbew is too big", node)
        return t, f"static_cast<{self.cpp(t)}>({value!r})"

    def e_Interp(self, node, expected):
        pieces = []
        for part in node.parts:
            if isinstance(part, str):
                pieces.append(cstring(part))
                continue
            t, v = self.expr(part, None)
            if t == VOID:
                err("this expwession has no vawue", part)
            pieces.append(cstring("NYone") if t == NULL else f"rawr::str({v})")
        return STW, self.tmp(STW, " + ".join(pieces))

    def e_Str(self, node, expected):
        return STW, cstring(node.value)

    def e_Bool(self, node, expected):
        return BOOW, "true" if node.value else "false"

    def e_NoneLit(self, node, expected):
        if expected is not None and expected.name == "opt":
            return expected, f"{self.cpp(expected)}()"
        return NULL, "rawr::Unit()"

    def e_Name(self, node, expected):
        if node.name == "sewf" and not self.exists("sewf", node):
            err("'sewf' only exists inside methods", node)
        if not self.exists(node.name, node) and canon(node, node.name) in self.fns:
            return self.function_value(node, expected)
        (t, cname), _ = self.lookup(node.name, node)
        return t, self.tmp(t, cname)

    def function_value(self, node, expected):
        """A named function used as a value."""
        key = canon(node, node.name)
        fn = self.fns[key]
        tparams = self.generic_params(fn)
        env = {}
        while expected is not None and expected.name == "opt":
            expected = expected.args[0]
        if tparams and expected is not None and expected.name == "fn":
            for p, t in zip(fn.params, expected.args):
                self.unify(p.type, t, env, tparams)
            if fn.ret:
                self.unify(fn.ret, expected.args[-1], env, tparams)
        if any(p not in env for p in tparams):
            err(f"can't infew the type parametews of '{node.name}', annotate the vawiable", node)
        cname, params, ret = self.instantiate(
            fn, env, f"f_{key}", ("f", key) + tuple(env[p] for p in tparams), node)
        t = Type("fn", tuple(params) + (ret,))
        return t, self.tmp(t, cname)

    def e_Lambda(self, node, expected):
        while expected is not None and expected.name == "opt":
            expected = expected.args[0]
        if expected is not None and expected.name == "fn" and len(expected.args) == len(node.params) + 1:
            return self.closure(node, expected.args[:-1], expected.args[-1])
        return self.closure(node, [None] * len(node.params), None)

    def closure(self, node, param_hints, ret_hint):
        outer, scope, decls, boxes = self.ctx, {}, [], []
        types = []
        for p, hint in zip(node.params, param_hints):
            if p.type is None and hint is None:
                err(f"annotate the type of '{p.name}'", p)
            t = self.resolve(p.type, outer.env) if p.type else hint
            types.append(t)
            decls.append(self.parameter(p, t, scope, boxes, outer.boxed))
        ret = self.resolve(node.ret, outer.env, allow_void=True) if node.ret else ret_hint
        ctx = self.ctx = Ctx(outer.env, ret, scope)
        ctx.scopes = outer.scopes + [scope]
        ctx.boxed, ctx.writable = outer.boxed, set(outer.writable)
        ctx.lines.append('rawr::Where keep("a closuwe");')
        ctx.lines += boxes
        for s in node.body:
            self.stmt(s)
        ret = ctx.ret or VOID
        if ret != VOID:
            if not self.returns(node.body):
                err("this closuwe does not retuwn a vawue on evewy path", node)
            self.emit('rawr::panic("unweachable");')
        self.ctx = outer
        t = Type("fn", tuple(types) + (ret,))
        body = "\n".join(ctx.lines)
        # [=] copies what it uses; shared vawiabwes are Cells, so copies share them
        return t, self.tmp(t, f"[=]({', '.join(decls)}) mutable -> {self.cpp(ret)} {{\n{body}\n}}")

    def parameter(self, p, t, scope, boxes, boxed):
        """Declare one parameter; returns its C++ declaration."""
        if p.name in scope:
            err(f"parametew '{p.name}' is repeated", p)
        if p.name != "sewf":
            self.check_name(p.name, p)
        c = self.fresh("v_" + p.name)
        if p.name in boxed:
            cell = self.fresh("c_" + p.name)
            boxes.append(f"rawr::Rc<rawr::Cell<{self.cpp(t)}>> {cell} = rawr::cell<{self.cpp(t)}>({c});")
            scope[p.name] = (t, f"{cell}->v")
        else:
            scope[p.name] = (t, c)
        return f"{self.cpp(t)} {c}"

    def call_value(self, t, v, args, node, expected=None):
        if t.name != "fn":
            err(f"{t} can't be called", node)
        params, ret = t.args[:-1], t.args[-1]
        if len(args) != len(params):
            err(f"this function takes {len(params)} awgument(s), got {len(args)}", node)
        values = [self.value(a, p) for a, p in zip(args, params)]
        self.emit(f"rawr::check_fn({v});")
        return self.result(ret, f"{v}({', '.join(values)})")

    def e_ListLit(self, node, expected):
        want = expected
        while want is not None and want.name == "opt":
            want = want.args[0]
        if want is not None and want.name in ("list", "arr"):
            elem = want.args[0]
            if want.name == "arr" and want.extra != len(node.items):
                err(f"expected {want.extra} items, got {len(node.items)}", node)
            values = [self.value(x, elem) for x in node.items]
            t = want
        else:
            if not node.items:
                err("can't infew the type of an empty list, annotate it", node)
            elem, first = self.expr(node.items[0], None)
            if elem in (VOID, NULL):
                err("can't infew the type of this list, annotate it", node)
            values = [first] + [self.value(x, elem) for x in node.items[1:]]
            t = Type("list", (elem,))
        cont = self.container(t)
        items = ", ".join(values)
        return t, self.tmp(t, f"{self.cpp(t)}(new {cont}(std::vector<{self.cpp(elem)}>{{{items}}}))")

    def e_RepeatLit(self, node, expected):
        want = expected
        while want is not None and want.name == "opt":
            want = want.args[0]
        # literal elements (like [[0; 3]; 3]) are built anew for every slot
        fresh = node.value.kind in ("ListLit", "RepeatLit", "MapLit", "StructLit")
        start = len(self.ctx.lines)
        if want is not None and want.name in ("list", "arr"):
            elem = want.args[0]
            v = self.value(node.value, elem)
        else:
            want = None
            elem, v = self.expr(node.value, None)
            if elem in (VOID, NULL):
                err("can't infew the type of this list, annotate it", node)
        build = []
        if fresh:
            build, self.ctx.lines[start:] = self.ctx.lines[start:], []
        t = want or Type("list", (elem,))
        if t.name == "arr":
            if node.count.kind != "Int" or node.count.value != t.extra:
                err(f"repeat count must be {t.extra}", node.count)
            n = str(t.extra)
        else:
            nt, n = self.expr(node.count, I32)
            if not is_int(nt):
                err("repeat count must be an integew", node.count)
            n = f"rawr::cast<long long>({n})"
        size = f", {t.extra}" if t.name == "arr" else ""
        repeat = f"rawr::repeat<{self.cpp(elem)}{size}>"
        if not fresh:
            return t, self.tmp(t, f"{repeat}({v}, {n})")
        out = self.tmp(t, f"{repeat}({self.cpp(elem)}(), {n})")
        k = self.fresh("k")
        self.emit(f"for (std::size_t {k} = 0; {k} < {out}->items.size(); ++{k}) {{")
        self.ctx.lines += build
        self.emit(f"{out}->items[{k}] = {v};")
        self.emit("}")
        return t, out

    def e_MapLit(self, node, expected):
        want = expected
        while want is not None and want.name == "opt":
            want = want.args[0]
        pairs = list(node.pairs)
        done = []
        if want is None or want.name != "map":
            if not pairs:
                err("can't infew the type of an empty HashMap, annotate it", node)
            k, v = pairs.pop(0)
            kt, kv = self.expr(k, None)
            vt, vv = self.expr(v, None)
            if not (is_int(kt) or kt in (STW, BOOW)) or vt in (VOID, NULL):
                err("can't infew the type of this HashMap, annotate it", node)
            want = Type("map", (kt, vt))
            done.append((kv, vv))
        done += [(self.value(k, want.args[0]), self.value(v, want.args[1])) for k, v in pairs]
        m = self.tmp(want, f"{self.cpp(want)}(new {self.container(want)}())")
        for k, v in done:
            self.emit(f"{m}->init({k}, {v});")
        return want, m

    def e_StructLit(self, node, expected):
        key = canon(node, node.name)
        if key not in self.structs:
            err(f"no stwuct named '{node.name}'", node)
        decl = self.structs[key]
        if decl.variants is not None:
            err(f"'{node.name}' is an enyum, pick a vawiant: {node.name}.{decl.variants[0][0]}", node)
        ftypes = dict(decl.fields)
        given = [f for f, _ in node.fields]
        if sorted(given) != sorted(ftypes):
            err(f"'{node.name}' needs exactly these fiewds: {', '.join(ftypes)}", node)
        env = {}
        want = expected
        while want is not None and want.name == "opt":
            want = want.args[0]
        if want is not None and want.name == "struct" and want.extra == key:
            env = dict(zip(decl.tparams, want.args))
        results = self.infer([(ftypes[f], e) for f, e in node.fields], env, decl.tparams)
        missing = [p for p in decl.tparams if p not in env]
        if missing:
            err(f"can't infew type parametew '{missing[0]}', annotate the vawiable", node)
        t = self.struct_type(key, tuple(env[p] for p in decl.tparams), node)
        info = self.struct_insts[t]
        obj = self.tmp(t, f"{self.cpp(t)}(new {info.cname}())")
        for (fname, e), (ft, fv) in zip(node.fields, results):
            self.emit(f"{obj}->m_{fname} = {self.coerce(ft, fv, info.fields[fname], e)};")
        return t, obj

    def e_New(self, node, expected):
        want = expected
        while want is not None and want.name == "opt":
            want = want.args[0]
        written = node.type
        if not written.args and want is not None and want.name == "struct" \
                and want.extra == canon(written, written.name):
            t = want
        else:
            t = self.resolve(written, self.ctx.env)
        if node.method is not None:
            if node.method != "zewos" or t.name != "list":
                err(f"nyew {t} has no '{node.method}', only nyew List<T>.zewos(n)", node)
            elem = t.args[0]
            if not (is_num(elem) or elem == BOOW):
                err(f"zewos needs nyumbews, nyot {elem}", node)
            if len(node.args) != 1:
                err("'zewos' takes 1 awgument(s)", node)
            nt, n = self.expr(node.args[0], I32)
            if not is_int(nt):
                err("zewos needs a whowe nyumbew of items", node)
            return t, self.tmp(t, f"rawr::repeat<{self.cpp(elem)}>({self.cpp(elem)}(), rawr::cast<long long>({n}))")
        if t.name in ("list", "map"):
            if node.args:
                err(f"nyew {t} stawts empty, it takes nyo awguments", node)
            return t, self.tmp(t, f"{self.cpp(t)}(new {self.container(t)}())")
        if t.name != "struct":
            err(f"can't make a nyew {t}", node)
        info = self.struct_insts[t]
        if info.variants is not None:
            err(f"can't nyew an enyum, pick a vawiant", node)
        if node.args and len(node.args) != len(info.fields):
            err(f"nyew {t} takes nyo awguments, ow one per fiewd: {', '.join(info.fields)}", node)
        obj = self.tmp(t, f"{self.cpp(t)}(new {info.cname}())")
        if node.args:
            for (field, ft), arg in zip(info.fields.items(), node.args):
                self.emit(f"{obj}->m_{field} = {self.value(arg, ft)};")
        else:
            for field, ft in info.fields.items():
                if ft.name in ("list", "map"):
                    self.emit(f"{obj}->m_{field} = {self.cpp(ft)}(new {self.container(ft)}());")
                elif ft.name in ("struct", "dyn", "arr", "fn", "resuwt"):
                    err(f"'{field}' has no empty vawue, give nyew {t} one awgument per fiewd", node)
        return t, obj

    def callback(self, node, elem, ret):
        """A function of one `elem`, for map and fiwtew."""
        if node.kind == "Lambda" and len(node.params) == 1:
            t, v = self.closure(node, [elem], ret)
        else:
            t, v = self.expr(node, Type("fn", (elem, ret or VOID)))
        if t.name != "fn" or len(t.args) != 2 or t.args[0] != elem or (ret and t.args[1] != ret):
            err(f"this needs a function fn({elem}) -> {ret or 'something'}, found {t}", node)
        if t.args[1] == VOID:
            err("the function has to retuwn something", node)
        self.emit(f"rawr::check_fn({v});")
        return t.args[1], v

    def each(self, kind, t, v, fn, node):
        """map and fiwtew, ovew a list ow the chawacters of a stwing."""
        filtering = kind in FILTERS
        text = t == STW
        if text:
            t, v = STRINGS, self.tmp(STRINGS, f"rawr::chars({v})")
        if t.name not in ("list", "arr"):
            err(f"'{kind}' wowks on lists and stwings, nyot {t}", node)
        elem = t.args[0]
        out_elem, f = self.callback(fn, elem, BOOW if filtering else None)
        if filtering:
            out_type = STW if text else Type("list", (elem,))
        else:
            out_type = Type("list", (out_elem,))
        if out_type == STW:
            out = self.tmp(STW, "std::string()")
        else:
            out = self.tmp(out_type, f"{self.cpp(out_type)}(new {self.container(out_type)}())")
        k, x = self.fresh("k"), self.fresh("x")
        self.emit(f"for (std::size_t {k} = 0; {k} < {v}->items.size(); ++{k}) {{")
        self.emit(f"{self.cpp(elem)} {x} = {v}->items[{k}];")
        if out_type == STW:
            self.emit(f"if ({f}({x})) {out} += {x};")
        elif filtering:
            self.emit(f"if ({f}({x})) {out}->items.push_back({x});")
        else:
            self.emit(f"{out}->items.push_back({f}({x}));")
        self.emit("}")
        return out_type, out

    def enum_named(self, base):
        """The key of the enyum that `base` names, or None."""
        if base.kind != "Name" or self.exists(base.name, base):
            return None
        key = canon(base, base.name)
        return key if key in self.structs and self.structs[key].variants is not None else None

    def variant(self, key, name, args, node, expected):
        """Shape.Ciwcle(2.0)"""
        decl = self.structs[key]
        wanted = dict(decl.variants)[name]
        if len(args) != len(wanted):
            err(f"'{name}' howds {len(wanted)} vawue(s), got {len(args)}", node)
        want = expected
        while want is not None and want.name in ("opt", "resuwt"):
            want = want.args[0]
        env = {}
        if want is not None and want.name == "struct" and want.extra == key:
            env = dict(zip(decl.tparams, want.args))
        results = self.infer(list(zip(wanted, args)), env, decl.tparams)
        missing = [p for p in decl.tparams if p not in env]
        if missing:
            err(f"can't infew type parametew '{missing[0]}', annotate the vawiable", node)
        t = self.struct_type(key, tuple(env[p] for p in decl.tparams), node)
        info = self.struct_insts[t]
        tag = list(info.variants).index(name)
        obj = self.tmp(t, f"{self.cpp(t)}(new {info.cname}())")
        self.emit(f"{obj}->tag = {tag};")
        for i, ((ft, fv), ftype, arg) in enumerate(zip(results, info.variants[name], args)):
            self.emit(f"{obj}->v{tag}_{i} = {self.coerce(ft, fv, ftype, arg)};")
        return t, obj

    def e_TupleLit(self, node, expected):
        want = expected
        while want is not None and want.name == "opt":
            want = want.args[0]
        if want is not None and want.name == "tup" and len(want.args) == len(node.items):
            t, values = want, [self.value(x, a) for x, a in zip(node.items, want.args)]
        else:
            pairs = [self.expr(x, None) for x in node.items]
            if any(pt in (VOID, NULL) for pt, _ in pairs):
                err("can't infew the type of this tupwe, annotate it", node)
            t, values = Type("tup", tuple(pt for pt, _ in pairs)), [v for _, v in pairs]
        return t, self.tmp(t, f"{self.cpp(t)}({', '.join(values)})")

    def e_Field(self, node, expected):
        key = self.enum_named(node.value)
        if key is not None and node.name in dict(self.structs[key].variants):
            return self.variant(key, node.name, [], node, expected)
        t, v = self.expr(node.value, None)
        if t.name == "tup":
            if not (node.name.isdigit() and int(node.name) < len(t.args)):
                err(f"{t} has items .0 to .{len(t.args) - 1}", node)
            item = t.args[int(node.name)]
            return item, self.tmp(item, f"std::get<{int(node.name)}>({v})")
        if t.name != "struct" or node.name not in self.struct_insts[t].fields:
            err(f"{t} has no fiewd '{node.name}'", node)
        ft = self.struct_insts[t].fields[node.name]
        return ft, self.tmp(ft, f"{v}->m_{node.name}")

    def e_Index(self, node, expected):
        t, place = self.place(node)
        return t, self.tmp(t, place)

    def e_Unary(self, node, expected):
        if node.op == "not":
            return BOOW, self.tmp(BOOW, f"!{self.cond(node.value)}")
        if node.op == "bitnyot":
            t, v = self.expr(node.value, expected)
            if not is_int(t):
                err(f"'bitnyot' needs an integew, found {t}", node)
            return t, self.tmp(t, f"static_cast<{self.cpp(t)}>(~{v})")
        if node.value.kind == "Int":
            return self.e_Int(node.value, expected, -node.value.value)
        if node.value.kind == "Float":
            return self.e_Float(node.value, expected, -1)
        t, v = self.expr(node.value, expected)
        if is_float(t):
            return t, self.tmp(t, f"-{v}")
        if not is_int(t) or t.name[0] == "u":
            err(f"can't negate {t}", node)
        sub = "wrap_sub" if node.mod.overflow else "sub"
        return t, self.tmp(t, f"rawr::{sub}<{self.cpp(t)}>(0, {v})")

    def operands(self, node, hint):
        """Evaluate both sides, letting a literal adapt to the other side."""
        def literal(e):
            if e.kind in ("Int", "Float", "NoneLit"):
                return True
            return e.kind == "Unary" and e.op == "minus" and literal(e.value)

        if literal(node.left) and not literal(node.right):
            rt, rv = self.expr(node.right, hint)
            lt, lv = self.expr(node.left, rt)
        else:
            lt, lv = self.expr(node.left, hint)
            rt, rv = self.expr(node.right, lt)
        return lt, lv, rt, rv

    def e_Binary(self, node, expected):
        op = node.op
        if op in ("and", "or"):
            out = self.tmp(BOOW, self.cond(node.left))
            self.emit(f"if ({'' if op == 'and' else '!'}{out}) {{")
            self.emit(f"{out} = {self.cond(node.right)};")
            self.emit("}")
            return BOOW, out
        if op == "in":
            lt, lv = self.expr(node.left, None)
            rt, rv = self.expr(node.right, None)
            if rt.name not in ("map", "list", "arr") or not comparable(rt.args[0]):
                err(f"'in' does not wowk on {rt}", node)
            return BOOW, self.tmp(BOOW, f"{rv}->has({self.coerce(lt, lv, rt.args[0], node.left)})")
        if op in ("==", "!="):
            lt, lv, rt, rv = self.operands(node, None)
            if NULL in (lt, rt):
                other, ov = (rt, rv) if lt == NULL else (lt, lv)
                if other.name != "opt":
                    err(f"{other} is never NYone", node)
                return BOOW, self.tmp(BOOW, f"{'!' if op == '==' else ''}{ov}.has")
            if lt.name in ("opt", "dyn"):
                rv, rt = self.coerce(rt, rv, lt, node.right), lt
            else:
                lv, lt = self.coerce(lt, lv, rt, node.left), rt
            if not comparable(lt):
                err(f"can't compawe {lt}", node)
            eq = f"({lv} == {rv})"
            return BOOW, self.tmp(BOOW, eq if op == "==" else f"!{eq}")
        if op in ("shift_weft", "shift_wight"):
            # the count can be any integew type, the wesuwt is the weft side's
            hint = expected
            while hint is not None and hint.name == "opt":
                hint = hint.args[0]
            lt, lv = self.expr(node.left, hint if hint is not None and is_int(hint) else None)
            rt, rv = self.expr(node.right, None)
            if not (is_int(lt) and is_int(rt)):
                err(f"'{op}' needs integews, got {lt} and {rt}", node)
            fn = "shl" if op == "shift_weft" else "shr"
            return lt, self.tmp(lt, f"rawr::{fn}<{self.cpp(lt)}>({lv}, static_cast<long long>({rv}))")
        ordering = op in ("<", ">", "<=", ">=")
        hint = None if ordering else expected
        while hint is not None and hint.name == "opt":
            hint = hint.args[0]
        lt, lv, rt, rv = self.operands(node, hint if hint is None or is_num(hint) else None)
        if lt != rt:
            err(f"'{op}' needs matching types, got {lt} and {rt} (cast with 'as')", node)
        if ordering:
            if not (is_num(lt) or lt == STW):
                err(f"can't ordew {lt}", node)
            return BOOW, self.tmp(BOOW, f"{lv} {op} {rv}")
        if lt == STW and op == "plus":
            return STW, self.tmp(STW, f"{lv} + {rv}")
        if op in ("bitand", "bitow", "bitxow"):
            if not is_int(lt):
                err(f"'{op}' needs integews, found {lt}", node)
            sym = {"bitand": "&", "bitow": "|", "bitxow": "^"}[op]
            return lt, self.tmp(lt, f"static_cast<{self.cpp(lt)}>({lv} {sym} {rv})")
        if is_int(lt):
            fn = {"plus": "add", "minyus": "sub", "muwtiply": "mul", "divide": "div", "moduwo": "mod"}[op]
            if node.mod.overflow:
                fn = "wrap_" + fn
            return lt, self.tmp(lt, f"rawr::{fn}<{self.cpp(lt)}>({lv}, {rv})")
        if is_float(lt):
            if op == "moduwo":
                return lt, self.tmp(lt, f"std::fmod({lv}, {rv})")
            sym = {"plus": "+", "minyus": "-", "muwtiply": "*", "divide": "/"}[op]
            return lt, self.tmp(lt, f"{lv} {sym} {rv}")
        err(f"'{op}' does not wowk on {lt}", node)

    def e_Is(self, node, expected):
        t, v = self.expr(node.value, None)
        if node.type.name == "None":
            if t.name != "opt":
                err(f"{t} is never NYone", node)
            cond = f"!{v}.has"
        else:
            cond, _ = self.type_test(t, v, self.resolve(node.type, self.ctx.env), node)
        return BOOW, self.tmp(BOOW, f"!({cond})" if node.negate else cond)

    def e_Cast(self, node, expected):
        want = self.resolve(node.type, self.ctx.env)
        t, v = self.expr(node.value, None)
        c = self.cpp(want)
        if t == want:
            return t, v
        if t == ANY:
            return want, self.tmp(want, f"rawr::any_get<{c}>({v})")
        if is_num(want) and (is_num(t) or t == BOOW):
            return want, self.tmp(want, f"rawr::cast<{c}>({v})")
        return want, self.tmp(want, self.coerce(t, v, want, node))

    def e_Try(self, node, expected):
        t, v = self.expr(node.value, None)
        ret = self.ctx.ret
        if self.ctx.top:
            err("'?' only wowks inside functions", node)
        if ret is None:
            err("write the retuwn type to use '?' in hewe", node)
        if t.name == "resuwt":
            if ret.name != "resuwt" or ret.args[1] != t.args[1]:
                err(f"'?' needs the function to retuwn Result<_, {t.args[1]}>", node)
            self.emit(f"if (!{v}.is_ok) return {self.cpp(ret)}::err({v}.e);")
        elif t.name == "opt":
            if ret.name != "opt":
                err("'?' on a nyuwwable needs the function to retuwn a nyuwwable", node)
            self.emit(f"if (!{v}.has) return {self.cpp(ret)}();")
        else:
            err(f"'?' needs a Result or T?, found {t}", node)
        return t.args[0], self.tmp(t.args[0], f"{v}.v")

    def e_Call(self, node, expected):
        func, args = node.func, node.args
        if func.kind == "Field":
            return self.method_call(node, func, args, expected)
        if func.kind != "Name":
            t, v = self.expr(func, None)
            return self.call_value(t, v, args, node)
        name = func.name
        if func.mod.trusted and name.startswith("nyative_"):
            return self.native(node, name[len("nyative_"):], args)
        if not self.exists(name, func):
            builtin = self.builtin_name(func)
            if builtin:
                return self.builtin(node, builtin, args, expected)
        if self.exists(name, func):
            t, v = self.expr(func, None)
            return self.call_value(t, v, args, node)
        key = canon(func, name)
        if key not in self.fns and name.split(".")[-1] in self.foreign:
            return self.foreign_call(node, name.split(".")[-1], args)
        if key not in self.fns:
            err(f"unknown function '{name}'{self.hint(name, node)}", node)
        return self.call(self.fns[key], {}, f"f_{key}", ("f", key), args, node, expected)

    def builtin(self, node, name, args, expected):
        def count(n):
            if len(args) != n:
                err(f"'{name}' takes {n} awgument(s)", node)

        def shown(a):
            t, v = self.expr(a, None)
            if t == VOID:
                err("this expwession has no vawue", a)
            return t, v, '"NYone"' if t == NULL else f"rawr::str({v})"

        if name == "pwint":
            # turned into text right away: a later awgument may change an earlier one
            parts = [self.tmp(STW, shown(a)[2]) for a in args]
            line = ' << " " << '.join(parts) if parts else '""'
            self.emit(f"std::cout << {line} << '\\n';")
            return VOID, ""
        if name == "range":
            err("'range' only wowks in a 'for' loop", node)
        if name == "enumewate":
            err("'enumewate' only wowks in a loop: foweach (i, x in enumewate(y))", node)
        if name in ("map", "fiwtew"):
            count(2)
            t, v = self.expr(args[0], None)
            return self.each(name, t, v, args[1], node)
        if name == "gc_live":
            count(0)
            return I32, self.tmp(I32, "rawr::cast<int32_t>(rawr::Obj::live())")
        if name in ("read_line", "read_line_raw"):
            count(0)
            code = "rawr::read_line()"
            return STW, self.tmp(STW, f"rawr::uwu({code}, {self.level})" if name == "read_line" else code)
        count(1)
        a = args[0]
        if name == "weak":
            want = expected
            while want is not None and want.name == "opt":
                want = want.args[0]
            if want is not None and want.name == "weak":
                target = want.args[0]
                v = self.value(a, target)
            else:
                target, v = self.expr(a, None)
                if target.name not in ("struct", "dyn", "list", "arr", "map"):
                    err(f"can't make a weak pointew to {target}", node)
            t = Type("weak", (target,))
            return t, self.tmp(t, f"{self.cpp(t)}({v})")
        if name == "str":
            return STW, self.tmp(STW, shown(a)[2])
        if name == "uwu":
            return STW, self.tmp(STW, f"rawr::uwu({self.value(a, STW)}, {self.level})")
        if name == "panic":
            self.emit(f"rawr::panic({self.value(a, STW)});")
            return VOID, ""
        if name == "len":
            t, v = self.expr(a, None)
            if t == STW:
                code = f"rawr::len({v})"
            elif t.name in ("list", "arr"):
                code = f"{v}->items.size()"
            elif t.name == "map":
                code = f"{v}->keys.size()"
            else:
                err(f"{t} has no length", node)
            return I32, self.tmp(I32, f"rawr::cast<int32_t>({code})")
        want = expected
        if name == "Some":
            inner = want.args[0] if want is not None and want.name == "opt" else None
            if inner is None:
                inner, v = self.expr(a, None)
                if inner in (VOID, NULL):
                    err("can't infew the type inside 'Some'", node)
            else:
                v = self.value(a, inner)
            t = Type("opt", (inner,))
            return t, self.tmp(t, f"{self.cpp(t)}::some({v})")
        while want is not None and want.name == "opt":
            want = want.args[0]
        if want is None or want.name != "resuwt":
            err(f"can't infew the Result type of '{name}', annotate the vawiable", node)
        ok = name == "Ok"
        v = self.value(a, want.args[0 if ok else 1])
        return want, self.tmp(want, f"{self.cpp(want)}::{'ok' if ok else 'err'}({v})")

    def native(self, node, name, args):
        """A C++ function only the standard library may call (namespace rawr::ny)."""
        params, ret = NATIVE_SIGNATURES[name]
        if len(args) != len(params):
            err(f"'{name}' takes {len(params)} awgument(s)", node)
        values = [self.value(a, p) for a, p in zip(args, params)]
        return self.result(ret, f"rawr::ny::{name}({', '.join(values)})")

    def foreign_call(self, node, name, args):
        """Call a C++ function from an incwuded header, converting both ways."""
        overloads = self.foreign[name]
        usable = [f for f in overloads if not f.problem]
        if not usable:
            err(f"can't call the C++ function '{name}': {overloads[0].problem}", node)
        fitting = [f for f in usable if f.required <= len(args) <= len(f.params)]
        if not fitting:
            err(f"'{name}' takes {len(usable[0].params)} awgument(s), got {len(args)}", node)
        function, values = fitting[0], []
        for a, p in zip(args, function.params):
            v = self.value(a, p.type)
            if p.type.name == "list":
                v = f"std::vector<{p.cpp}>({v}->items.begin(), {v}->items.end())"
            elif p.cpp == "char*":
                v = f"{v}.c_str()"
            values.append(v)
        code, ret = f"::{name}({', '.join(values)})", function.ret
        if ret.type.name == "list":
            made = self.fresh("r")
            self.emit(f"auto {made} = {code};")
            item = self.cpp(ret.type.args[0])
            code = (f"{self.cpp(ret.type)}(new {self.container(ret.type)}("
                    f"std::vector<{item}>({made}.begin(), {made}.end())))")
        elif ret.cpp == "char*":
            code = f"rawr::from_c({code})"
        return self.result(ret.type, code)

    def as_method(self, node, func, args, expected, owner):
        """str.repwace(text, a, b) is text.repwace(a, b)."""
        if not args:
            err(f"{owner}.{func.name}(...) needs the vawue to wowk on fiwst", node)
        field = made("Field", func, value=args[0], name=func.name)
        call = made("Call", node, func=field, args=args[1:], purred=len(args) == 1, owner=owner)
        return self.method_call(call, field, args[1:], expected)

    def method_call(self, node, func, args, expected):
        base, name = func.value, func.name
        key = self.enum_named(base)
        if key is not None and name in dict(self.structs[key].variants):
            if node.purred or not args:
                err(f"'{name}' howds nyothing, write {base.name}.{name}", node)
            return self.variant(key, name, args, node, expected)
        if base.kind == "Name" and base.name in ("str", "chawacter", "List", "HashMap") \
                and not self.exists(base.name, base):
            return self.as_method(node, func, args, expected, base.name)
        if base.kind == "Name" and not self.exists(base.name, base) and canon(base, base.name) in self.structs:
            # static function: Cat.new(...)
            owner = canon(base, base.name)
            decl = self.structs[owner]
            want = expected
            while want is not None and want.name in ("opt", "resuwt"):
                want = want.args[0]
            for impl in self.impls.get(owner, []):
                for m in impl.methods:
                    if m.name != name:
                        continue
                    if m.params and m.params[0].name == "sewf" and args:
                        return self.as_method(node, func, args, expected, owner)
                    if decl.tparams:
                        if want is None or want.name != "struct" or want.extra != owner:
                            err(f"annotate the vawiable so {base.name}'s type parametews are known", node)
                        t = want
                    else:
                        t = self.struct_type(owner, (), node)
                    info = self.struct_insts[t]
                    fn, env = info.methods[name]
                    if node.purred:
                        err(f"'*purrs*' is fow methods of an object, write {base.name}.{name}()", node)
                    return self.call(fn, env, f"f_{owner}_{name}", ("m", t, name), args, node, expected)
            err(f"'{base.name}' has no function '{name}'", node)
        t, v = self.expr(base, None)
        owner = getattr(node, "owner", None)
        if owner is not None:
            wanted = {"str": "str", "chawacter": "str", "List": "list", "HashMap": "map"}.get(owner)
            if (t.name != wanted) if wanted else not (t.name == "struct" and t.extra == owner):
                err(f"{owner}.{name}(...) needs a {owner.split('.')[-1]} fiwst, found {t}", node)

        def check(n):
            if len(args) != n:
                err(f"'{name}' takes {n} awgument(s)", node)

        def purr(takes):
            """Methods with no awguments are called with *purrs*, and only that way."""
            if takes == 0 and not node.purred:
                err(f"'{name}' takes no awguments, so it has to purr: "
                    f"write ({source_of(func)}) *purrs*", node)
            if takes and node.purred:
                err(f"'{name}' takes {takes} awgument(s), write {source_of(func)}(...)", node)

        if t.name == "struct" and name in self.struct_insts[t].methods:
            info = self.struct_insts[t]
            fn, env = info.methods[name]
            if not fn.params or fn.params[0].name != "sewf":
                err(f"call this one as {t.extra}.{name}(...)", node)
            purr(len(fn.params) - 1)
            key = ("m", t, name)
            if not self.generic_params(fn):
                self.method_sig(info, name)
            return self.call(fn, env, f"f_{t.extra}_{name}", key, args, node, expected, receiver=v)
        if t.name == "struct" and name in self.struct_insts[t].fields:
            ft = self.struct_insts[t].fields[name]
            if node.purred:
                err(f"'{name}' is a fiewd, nyot a method, write {source_of(func)}()", node)
            return self.call_value(ft, self.tmp(ft, f"{v}->m_{name}"), args, node)
        if t.name == "weak" and name == "upgwade":
            purr(0)
            check(0)
            return self.result(Type("opt", (t.args[0],)), f"{v}.upgrade()")
        if t.name == "dyn" and name in self.trait_sig(t.extra):
            params, ret = self.trait_sig(t.extra)[name]
            purr(len(params))
            check(len(params))
            values = [self.value(a, p) for a, p in zip(args, params)]
            return self.result(ret, f"{v}->m_{name}({', '.join(values)})")
        if t.name == "map" and name in ("get", "has"):
            check(1)
            key = self.value(args[0], t.args[0])
            out = BOOW if name == "has" else Type("opt", (t.args[1],))
            return self.result(out, f"{v}->{name}({key})")
        if t == STW and name in STR_METHODS:
            params, ret, code = STR_METHODS[name]
            purr(len(params))
            check(len(params))
            values = [self.value(a, p) for a, p in zip(args, params)]
            return self.result(ret, code.format(v, *values))
        if t == STW and name in CHAR_AT:
            check(1)
            it, iv = self.expr(args[0], I32)
            if not is_int(it):
                err("index must be an integew", args[0])
            return self.result(STW, f"rawr::ny::chaw_at({v}, rawr::cast<long long>({iv}))")
        if is_int(t) and name == "chaw":
            purr(0)
            check(0)
            return self.result(STW, f"rawr::ny::chaw(rawr::cast<long long>({v}))")
        if (t == STW or t.name in ("list", "arr")) and (name in FILTERS or name == "map"):
            check(1)
            return self.each(name, t, v, args[0], node)
        if t.name in ("list", "arr") and name == "join" and t.args[0] == STW:
            check(1)
            return self.result(STW, f"rawr::ny::join({v}->items, {self.value(args[0], STW)})")
        if t.name in ("list", "arr") and name in ("has", "contains") and comparable(t.args[0]):
            check(1)
            return self.result(BOOW, f"{v}->has({self.value(args[0], t.args[0])})")
        if t == STW and name == "itewate":
            purr(0)
            check(0)
            return self.result(STRINGS, f"rawr::chars({v})")
        if t.name == "list" and name == "sowt":
            purr(0)
            check(0)
            if not (is_num(t.args[0]) or t.args[0] == STW):
                err(f"can't sowt a {t}", node)
            return self.result(Type("resuwt", (t, STW)), f"rawr::sorted({v})")
        if t.name == "list" and name == "extend":
            check(1)
            other = self.value(args[0], t)
            return self.result(Type("resuwt", (t, STW)), f"rawr::extended({v}, {other})")
        if t.name == "list" and name == "push":
            check(1)
            self.emit(f"{v}->items.push_back({self.value(args[0], t.args[0])});")
            return VOID, ""
        if t.name == "list" and name == "pop":
            purr(0)
            check(0)
            return self.result(Type("opt", (t.args[0],)), f"{v}->pop()")
        if t.name in ("opt", "resuwt"):
            flag = "has" if t.name == "opt" else "is_ok"
            if name == ("is_some" if t.name == "opt" else "is_ok"):
                purr(0)
                check(0)
                return self.result(BOOW, f"{v}.{flag}")
            if name == "unwrap":
                purr(0)
                check(0)
                self.emit(f'if (!{v}.{flag}) rawr::panic("unwrap faiwed on " + rawr::str({v}));')
                return self.result(t.args[0], f"{v}.v")
            if name == "unwrap_or":
                check(1)
                other = self.value(args[0], t.args[0])
                return self.result(t.args[0], f"{v}.{flag} ? {v}.v : {other}")
        err(f"{t} has no method '{name}'", node)

    # ================================================== driver
    def function_body(self, fn, env, sig):
        cname, params, ret = sig
        scope, boxes, boxed = {}, [], boxed_names(fn.body)
        self.ctx = Ctx(env, ret, scope)
        self.ctx.boxed = boxed
        decls = [self.parameter(p, t, scope, boxes, boxed) for p, t in zip(fn.params, params)]
        if not fn.mod.trusted:
            owner = env.get("Sewf")
            called = f"{owner.extra}.{fn.name}" if owner is not None else fn.name
            self.ctx.lines.append(f"rawr::Where keep({cliteral(called)});")
        self.ctx.lines += boxes
        for s in fn.body:
            self.stmt(s)
        if ret is None:
            ret = self.ctx.ret or VOID
        if ret != VOID:
            if not self.returns(fn.body):
                err(f"'{fn.name}' does not retuwn a vawue on evewy path", fn)
            self.emit('rawr::panic("unweachable");')
        head = f"static {self.cpp(ret)} {cname}({', '.join(decls)})"
        self.out_protos.append(head + ";")
        self.out_funcs.append(head + " {\n" + "\n".join(self.ctx.lines) + "\n}")
        return ret

    def compile(self):
        # non-generic items are always checked, even if unused
        for name, decl in self.structs.items():
            if not decl.tparams:
                self.struct_type(name, (), decl)
        for name in self.traits:
            self.trait_sig(name)
        for name, fn in self.fns.items():
            if not self.generic_params(fn) and not (fn.ret is None and gives_value(fn.body)):
                self.recoverably(lambda: self.instantiate(fn, {}, f"f_{name}", ("f", name)))

        # top level statements run first (impowted files befowe their impowters)
        top = Ctx({}, VOID, {}, top=True)
        top.scopes = []  # nothing open: decwawations become gwobaws
        statements = [x for m in self.modules for x in m.items
                      if x.kind not in ("Fn", "Struct", "Trait", "Impl")]
        top.boxed = boxed_names(statements)
        self.ctx = top
        for x in statements:
            self.stmt(x)
        for name, fn in self.fns.items():  # these may use any globaw
            if not self.generic_params(fn) and fn.ret is None and gives_value(fn.body):
                self.ctx = top
                self.recoverably(lambda: self.instantiate(fn, {}, f"f_{name}", ("f", name)))
        self.ctx = top
        main = self.fns.get("main")
        if main is not None:
            if main.params or main.tparams:
                err("'main' takes no parametews", main)
            cname, _, ret = self.instantiate(main, {}, "f_main", ("f", "main"))
            if ret.name == "resuwt":
                r = self.tmp(ret, f"{cname}()")
                self.emit(f'if (!{r}.is_ok) rawr::panic("main retuwned " + rawr::str({r}));')
            else:
                self.emit(f"{cname}();")

        while self.jobs or self.pending:
            if self.pending:
                t, name = self.pending.pop(0)
                info = self.struct_insts[t]
                fn = info.methods[name][0]
                if not self.generic_params(info.methods[name][0]):
                    self.method_sig(info, fn.name)
            else:
                job = self.jobs.pop(0)
                self.recoverably(lambda: self.function_body(*job))
        if self.problems:
            raise bundle(self.problems)
        return self.assemble(top.lines)

    def assemble(self, main_lines):
        with open(os.path.join(os.path.dirname(__file__), "runtime.hpp"), encoding="utf-8") as f:
            out = [f.read()]
        out += [text.replace("#pragma once", "") for m in self.modules for text in m.cpp_includes]
        structs = list(self.struct_insts.values())
        out += [f"struct {s.cname};" for s in structs]
        out += [f"struct I_{mangle(n)};" for n in self.traits]
        for name in self.traits:
            out.append(f"struct I_{mangle(name)} : virtual rawr::Obj {{")
            out.append("virtual std::string show() const = 0;")
            for m, (params, ret) in self.trait_sig(name).items():
                out.append(f"virtual {self.cpp(ret)} m_{m}({', '.join(map(self.cpp, params))}) = 0;")
            out.append("};")
        defs = []
        for s in structs:
            bases = ", ".join(["virtual rawr::Obj"] + [f"I_{mangle(t)}" for t in s.traits])
            out.append(f"struct {s.cname} : {bases} {{")
            out += [f"{self.cpp(t)} m_{f}{{}};" for f, t in s.fields.items()]
            if s.variants is not None:
                out.append("int tag = 0;")
                out += [f"{self.cpp(t)} v{tag}_{i}{{}};"
                        for tag, types in enumerate(s.variants.values()) for i, t in enumerate(types)]
                out.append("bool same(const rawr::Obj& other) const override;")
            out.append(f"{s.cname}();\n~{s.cname}() override;")
            out.append(f"std::string show() const{' override' if s.traits else ''};")
            defs.append(f"{s.cname}::{s.cname}() = default;\n{s.cname}::~{s.cname}() = default;")
            parts = [f'"{", " if i else ""}{f}: " + rawr::str(m_{f})' for i, f in enumerate(s.fields)]
            body = " + ".join([f'std::string("{s.decl.name} {{ ")'] + parts + ['" }"'])
            if s.variants is not None:
                shown, equal = [], []
                for tag, (vname, types) in enumerate(s.variants.items()):
                    items = ' + ", " + '.join(f"rawr::str(v{tag}_{i})" for i in range(len(types)))
                    text = f'std::string("{vname}(") + {items} + ")"' if types else f'std::string("{vname}")'
                    shown.append(f"case {tag}: return {text};")
                    tests = [f"v{tag}_{i} == o->v{tag}_{i}" if comparable(t) or t.name in ("list", "arr", "map")
                             else "false" for i, t in enumerate(types)]
                    equal.append(f"case {tag}: return {' && '.join(tests) or 'true'};")
                defs.append(f"std::string {s.cname}::show() const {{ switch (tag) {{ {' '.join(shown)} }} return \"\"; }}")
                defs.append(f"bool {s.cname}::same(const rawr::Obj& other) const {{\n"
                            f"const auto* o = dynamic_cast<const {s.cname}*>(&other);\n"
                            f"if (!o || o->tag != tag) return false;\n"
                            f"switch (tag) {{ {' '.join(equal)} }} return false; }}")
            else:
                defs.append(f"std::string {s.cname}::show() const {{ return {body}; }}")
            for trait in s.traits:
                for m, (params, ret) in self.trait_sig(trait).items():
                    target = s.sigs[m][0]
                    decl = [f"{self.cpp(p)} a{i}" for i, p in enumerate(params)]
                    call = ", ".join([f"rawr::Rc<{s.cname}>(this)"] + [f"a{i}" for i in range(len(params))])
                    out.append(f"{self.cpp(ret)} m_{m}({', '.join(map(self.cpp, params))}) override;")
                    defs.append(f"{self.cpp(ret)} {s.cname}::m_{m}({', '.join(decl)}) "
                                f"{{ return {target}({call}); }}")
            out.append("};")
        out += self.out_protos + self.out_globals + defs + self.out_funcs
        out.append("static void rawr_toplevel() {\n" + "\n".join(main_lines) + "\n}")
        out.append("int main(int argc, char** argv) {\nstd::ios::sync_with_stdio(false);\n"
                   "for (int i = 1; i < argc; ++i) rawr::program_args().push_back(argv[i]);\nrawr_toplevel();\nreturn 0;\n}")
        return "\n".join(out) + "\n"


def compile_source(source, path=None, level=2, rude=False, packages=None):
    """rawrx3 source text -> C++ source text. Raises RawrError, which carries
    every mistake found. `path` is used to find impowts (default: the cuwwent
    directowy). `level` is how silly strings get: 1 smol, 2 uwu, 3 sugoi.
    `rude` turns the cute rules off (see pwease "FUCK OFF")."""
    rude = rude or bool(RUDE_DIRECTIVE.search(source))
    problems = []
    try:
        modules = load(source, path, level, rude, problems, packages)
        if not all(p.soft for p in problems):
            raise bundle(problems)
        try:
            compiler = Compiler(modules, level)
            code = compiler.compile()
        except RawrError as e:
            raise bundle(problems + e.all()) from None
        if problems:
            raise bundle(problems)
        return code
    except RawrError as e:
        if problems and e not in problems and not e.others:
            raise bundle(problems + [e]) from None
        raise
    except RecursionError:
        raise RawrError("pwogram is nested too deeply") from None
