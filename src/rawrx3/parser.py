"""Recursive descent parser. Nodes are tiny generic objects: Node(kind, pos, **fields)."""
from .errors import RawrError
from .lexer import lex


class Module:
    """One source file, and how names written in it resolve."""

    def __init__(self, source, path=None, prefix="", level=2, rude=False, trusted=False, problems=None):
        self.source, self.path = source, path
        self.rude, self.trusted = rude, trusted
        self.problems = [] if problems is None else problems
        self.private, self.natives = set(), {}
        self.overflow = False  # pwease "ALLOW_OVERFLOW"
        self.includes = []    # [(path, pos)]
        self.cpp_includes = []
        self.impolite = []    # positions where a pwease is missing
        self.level = level
        self.prefix = prefix  # "" for the main file, "shapes." for imports
        self.imports = {}     # alias -> Module
        self.fwom = {}        # local name -> canonical name
        self.requests = []    # [(dotted path, alias, [(name, local name)] or None, pos)]
        self.top_names = set()
        self.items = []


class Node:
    current = None  # module being parsed

    def __init__(self, kind, pos, **fields):
        self.mod = Node.current
        self.kind = kind
        self.pos = pos
        self.__dict__.update(fields)


COMPOUND = ("plus", "minyus", "muwtiply", "divide", "moduwo",
            "bitand", "bitow", "bitxow", "shift_weft", "shift_wight")
BINARY = [  # lowest precedence first
    ("or",),
    ("and",),
    ("==", "!=", "<", ">", "<=", ">=", "in", "is"),
    ("bitow",),
    ("bitxow",),
    ("bitand",),
    ("shift_weft", "shift_wight"),
    ("plus", "minyus"),
    ("muwtiply", "divide", "moduwo"),
]


class Parser:
    def __init__(self, module):
        Node.current = self.module = module
        self.aliases = set()
        first = len(module.problems)
        self.toks = lex(module.source, module.level, rude=module.rude, trusted=module.trusted,
                        problems=module.problems)
        for problem in module.problems[first:]:
            problem.module = module
        self.i = 0
        self.no_struct = False  # True while parsing `if x {` style headers

    # ---- helpers
    @property
    def tok(self):
        return self.toks[self.i]

    def is_(self, value):
        return self.tok.kind in ("op", "kw", "ident") and self.tok.value == value

    def next(self):
        t = self.tok
        self.i += 1
        return t

    def eat(self, value):
        if self.is_(value):
            return self.next()

    def expect(self, value):
        if not self.is_(value):
            self.fail(f"expected '{value}' but found '{self.tok.value}'")
        return self.next()

    def fail(self, msg):
        raise RawrError(msg, self.tok.pos)

    def name(self):
        if self.tok.kind != "ident":
            self.fail(f"expected a name but found '{self.tok.value}'")
        return self.next().value

    def qualified(self):
        """A name, possibly prefixed by an imported module's alias."""
        name = self.name()
        if name in self.aliases and self.eat("."):
            name += "." + self.name()
        return name

    def path(self):
        """A module path: n-nya.math~ or nya.math"""
        if self.tok.kind == "str":
            return self.next().value
        path = [self.name()]
        while self.eat("."):
            path.append(self.name())
        return ".".join(path)

    def imported(self):
        name = self.name()
        return name, self.name() if self.eat("as") else name

    def directive(self):
        """pwease incwude "file" or pwease "DIRECTIVE". Returns True if there was one."""
        if not self.is_("pwease"):
            return False
        after = self.toks[self.i + 1:self.i + 3]
        pos = self.tok.pos
        if after[0].kind == "str":
            self.next()
            word = self.next().value
            if word == "ALLOW_OVERFLOW":
                self.module.overflow = True
            elif word != "FUCK OFF":
                self.report(f"unknown diwective '{word}'", pos)
        elif after[0].value in ("incwude", "include") and after[1].kind == "str":
            self.next()
            self.next()
            self.module.includes.append((self.next().value, pos))
        else:
            return False
        self.eat(":3")
        return True

    def imports(self):
        while True:
            if self.directive():
                continue
            if not (self.is_("impowt") or self.is_("fwom")):
                return
            pos, word = self.tok.pos, self.next().value
            path = self.path()
            alias, names = path.split(".")[-1], None
            if self.eat("as"):
                alias = self.name()
                if word == "fwom":
                    self.aliases.add(alias)
            if word == "fwom":
                self.expect("impowt")
                if self.eat("{"):  # impowt { a, b, } over as many lines as you like
                    names = self.comma_list("}", self.imported)
                else:
                    names = [self.imported()]
                    while self.eat(","):
                        names.append(self.imported())
                if alias in self.aliases:
                    self.module.requests.append((path, alias, None, pos))
            else:
                self.aliases.add(alias)
            self.end()
            self.module.requests.append((path, alias, names, pos))

    def report(self, msg, pos, fix=None, soft=True):
        self.module.problems.append(RawrError(msg, pos, self.module, fix, soft))

    def end(self):
        if not self.eat(":3"):
            prev = self.toks[self.i - 1]
            mark = ";" if self.module.rude else ":3"
            length = len(str(prev.value)) if prev.kind in ("ident", "kw", "op", "int") else 0
            column = prev.pos[1] + length
            fix = (column, column, f" {mark}") if length else None
            self.report(f"missing '{mark}' at the end of this statement", prev.pos, fix, soft=False)

    def recover(self, error):
        """Skip the rest of a broken statement."""
        error.module = self.module
        self.module.problems.append(error)
        depth = 0
        while self.tok.kind != "eof":
            if self.is_("{"):
                depth += 1
            elif self.is_("}"):
                if not depth:
                    return
                depth -= 1
                if not depth:
                    self.next()
                    return
            elif self.is_(":3") and not depth:
                self.next()
                return
            self.next()

    def comma_list(self, close, item):
        items = []
        while not self.eat(close):
            items.append(item())
            if not self.eat(","):
                self.expect(close)
                break
        return items

    # ---- types
    def type_(self):
        pos = self.tok.pos
        if self.eat("("):  # a tupwe (A, B), or grouping as in (fn() -> i32)?
            node = self.type_()
            if self.eat(","):
                node = Node("Type", pos, name="()", args=[node] + self.comma_list(")", self.type_))
            else:
                self.expect(")")
            while self.eat("?"):
                node = Node("Type", pos, name="?", args=[node])
            return node
        if self.eat("fn"):
            self.expect("(")
            params = self.comma_list(")", self.type_)
            ret = self.type_() if self.eat("->") else Node("Type", pos, name="None", args=[])
            return Node("Type", pos, name="fn", args=params + [ret])
        if self.eat("["):
            elem = self.type_()
            self.expect(";")
            if self.tok.kind != "int":
                self.fail("awway size must be an integer")
            size = self.next().value
            self.expect("]")
            node = Node("Type", pos, name="[]", args=[elem], size=size)
        elif self.eat("dyn"):
            node = Node("Type", pos, name="dyn", args=[], trait=self.qualified())
        elif self.eat("NYone"):
            node = Node("Type", pos, name="None", args=[])
        else:
            name = self.qualified()
            args = []
            if self.eat("<"):
                args = self.comma_list(">", self.type_)
            node = Node("Type", pos, name=name, args=args)
        while self.is_("?") or self.is_("??"):
            self.next()
            node = Node("Type", pos, name="?", args=[node])
        return node

    def type_params(self):
        return self.comma_list(">", self.name) if self.eat("<") else []

    # ---- items
    def program(self):
        items = []
        self.imports()
        while self.tok.kind != "eof":
            start = self.i
            try:
                if self.directive():
                    continue
                if self.is_("impowt") or self.is_("fwom"):
                    self.fail("impowts go at the top of the file")
                private = bool(self.eat("pwivate"))
                item = self.item()
                if private:
                    name = getattr(item, "name", None) or getattr(getattr(item, "target", None), "name", None)
                    if item.kind in ("Fn", "Struct", "Trait", "Declare", "Assign") and name:
                        self.module.private.add(name)
                    else:
                        self.report("only functions, stwucts, dyns and vawiables can be pwivate", item.pos)
                items.append(item)
            except RawrError as e:
                self.recover(e)
                if self.i == start or self.is_("}"):
                    self.next()
        return items

    def item(self):
        if self.is_("pwease") and self.toks[self.i + 1].value in ("fn", "stwuct", "enyum", "dyn", "impl"):
            self.next()
        if self.is_("fn") and self.toks[self.i + 1].value != "(":
            item = self.function()
        elif self.is_("stwuct"):
            item = self.struct()
        elif self.is_("enyum"):
            item = self.enum()
        elif self.is_("dyn") and [t.value for t in self.toks[self.i + 2:self.i + 3]] == ["{"]:
            item = self.trait()
        elif self.is_("impl"):
            item = self.impl()
        else:
            return self.statement()
        self.eat(":3")
        return item

    def signature(self):
        pos = self.expect("fn").pos
        name = self.name()
        tparams = self.type_params()
        self.expect("(")

        def param():
            ppos = self.tok.pos
            pname = self.name()
            ptype = None
            if pname != "sewf":
                self.expect(":")
                ptype = self.type_()
            return Node("Param", ppos, name=pname, type=ptype)

        params = self.comma_list(")", param)
        ret = self.type_() if self.eat("->") else None
        return Node("Fn", pos, name=name, tparams=tparams, params=params, ret=ret, body=None)

    def function(self):
        fn = self.signature()
        fn.body = self.block()
        return fn

    def struct(self):
        pos = self.expect("stwuct").pos
        name = self.name()
        tparams = self.type_params()
        self.expect("{")
        fields = []
        while not self.eat("}"):
            fname = self.name()
            self.expect(":")
            fields.append((fname, self.type_()))
            if not (self.eat(",") or self.eat(":3")) and not self.is_("}"):
                self.fail("expected ',' or ':3' between fiewds")
        return Node("Struct", pos, name=name, tparams=tparams, fields=fields, variants=None)

    def enum(self):
        """enyum Shape { Dot, Ciwcle(f64), Box(f64, f64) }"""
        pos = self.expect("enyum").pos
        name = self.name()
        tparams = self.type_params()
        self.expect("{")

        def variant():
            vname = self.name()
            return vname, self.comma_list(")", self.type_) if self.eat("(") else []

        variants = self.comma_list("}", variant)
        return Node("Struct", pos, name=name, tparams=tparams, fields=[], variants=variants)

    def trait(self):
        pos = self.expect("dyn").pos
        name = self.name()
        self.expect("{")
        methods = []
        while not self.eat("}"):
            methods.append(self.signature())
            self.end()
        return Node("Trait", pos, name=name, methods=methods)

    def impl(self):
        pos = self.expect("impl").pos
        tparams = self.type_params()
        target, trait = self.type_(), None
        if self.eat("for"):
            trait, target = target.name, self.type_()
        self.expect("{")
        methods = []
        while not self.eat("}"):
            methods.append(self.function())
            self.eat(":3")
        return Node("Impl", pos, tparams=tparams, target=target, trait=trait, methods=methods)

    # ---- statements
    def block(self):
        self.expect("{")
        old, self.no_struct = self.no_struct, False
        stmts, count = [], 0
        while not self.eat("}"):
            if self.tok.kind == "eof":
                self.fail("missing '}'")
            count += 1
            pos, start = self.tok.pos, self.i
            if count % 13 in (6, 0) and not self.is_("pwease") \
                    and not (self.module.rude or self.module.trusted):
                self.module.impolite.append(pos)
                self.report(f"statement #{count} of this block has to ask nicely, "
                            "stawt it with 'pwease'", pos, (pos[1], pos[1], "pwease "))
            try:
                stmts.append(self.statement())
            except RawrError as e:
                self.recover(e)
                if self.i == start:
                    self.next()
        self.no_struct = old
        return stmts

    def header(self):
        old, self.no_struct = self.no_struct, True
        expr = self.expr()
        self.no_struct = old
        return expr

    def statement(self):
        self.eat("pwease")
        t = self.tok
        pos = t.pos
        if t.kind == "kw" and (t.value in ("stwuct", "enyum", "impl", "impowt", "fwom") or (
                t.value == "fn" and self.toks[self.i + 1].value != "(")):
            self.fail(f"'{t.value}' is only awwowed at the top level")
        if self.is_("{"):
            node = Node("Block", pos, body=self.block())
        elif self.eat("if"):
            arms = [(self.header(), self.block())]
            while self.eat("ewif"):
                arms.append((self.header(), self.block()))
            other = self.block() if self.eat("ewse") else None
            node = Node("If", pos, arms=arms, other=other)
        elif self.eat("whiwe"):
            node = Node("While", pos, cond=self.header(), body=self.block())
        elif self.eat("for") or self.foweach():
            node = self.loop(pos)
        elif self.eat("match"):
            node = self.match(pos)
        else:
            node = self.simple()
            self.end()
            return node
        self.eat(":3")  # optional after a block
        return node

    def foweach(self):
        """`foweach` stays a normal name unless it is followed like a loop."""
        if not (self.tok.kind == "ident" and self.tok.value == "foweach"):
            return False
        i = self.i + 1
        if self.toks[i].value == "(":
            i += 1
        if self.toks[i].kind != "ident" or self.toks[i + 1].value not in (":", ",", "in"):
            return False
        self.next()
        return True

    def loop(self, pos):
        """for x in y { } / foweach (i: T, x: U in enumewate(y)) { }"""
        grouped = bool(self.eat("("))

        def variable():
            vpos = self.tok.pos
            name = self.name()
            return Node("Var", vpos, name=name, type=self.type_() if self.eat(":") else None)

        names = [variable()]
        while self.eat(","):
            names.append(variable())
        self.expect("in")
        if grouped:
            items = self.expr()
            self.expect(")")
        else:
            items = self.header()
        return Node("For", pos, vars=names, iter=items, body=self.block())

    def lists_targets(self):
        """Is this the `,` of `a, b = ...`?"""
        depth = 0
        for token in self.toks[self.i:]:
            value = token.value if token.kind in ("op", "end") else None
            if value in ("(", "["):
                depth += 1
            elif value in (")", "]"):
                depth -= 1
            elif token.kind == "eof" or value in ("{", "}", "=>", ":3"):
                return False
            elif value == "=" and not depth:
                return True
        return False

    def assignable(self, expr):
        if expr.kind not in ("Name", "Field", "Index"):
            raise RawrError("you can't assign to that", expr.pos)
        return expr

    def simple(self):
        pos = self.tok.pos
        if self.eat("retuwn"):
            value = None if self.is_(":3") else self.expr()
            return Node("Return", pos, value=value)
        if self.is_("bweak") or self.is_("continyue") or self.is_("pass"):
            return Node(self.next().value.title(), pos)
        if self.eat("globaw"):
            names = [self.qualified()]
            while self.eat(","):
                names.append(self.qualified())
            return Node("Global", pos, names=names)
        if self.eat("assewt"):
            cond = self.expr()
            msg = self.expr() if self.eat(",") else None
            return Node("Assert", pos, cond=cond, msg=msg)
        if self.tok.kind == "ident" and self.toks[self.i + 1].value == ":":
            name = self.name()
            self.expect(":")
            type_ = None if self.is_("=") else self.type_()
            self.expect("=")
            return Node("Declare", pos, name=name, type=type_, value=self.expr())
        expr = self.expr()
        if self.is_("++") or self.is_("--"):
            op = "plus" if self.next().value == "++" else "minyus"
            return Node("Assign", pos, target=self.assignable(expr), value=Node("Int", pos, value=1), op=op)
        if self.is_(",") and self.lists_targets():
            targets = [self.assignable(expr)]
            while self.eat(","):
                targets.append(self.assignable(self.expr()))
            self.expect("=")
            values = [self.expr()]
            while self.eat(","):
                values.append(self.expr())
            return Node("Multi", pos, targets=targets, values=values)
        op = None
        if self.tok.value in COMPOUND and self.toks[self.i + 1].value == "=":
            op = self.next().value
        if self.eat("="):
            return Node("Assign", pos, target=self.assignable(expr), value=self.expr(), op=op)
        return Node("ExprStmt", pos, expr=expr)

    def match(self, pos):
        subject = self.header()
        self.expect("{")
        arms = []
        while not self.eat("}"):
            self.eat("case")  # optional
            pattern = self.pattern()
            guard = self.expr() if self.eat("if") else None
            self.expect("=>")
            if self.is_("{"):
                body = self.block()
                _ = self.eat(",") or self.eat(":3")
            else:
                body = [self.arm()]
            arms.append((pattern, guard, body))
        return Node("Match", pos, subject=subject, arms=arms)

    def arm(self):
        """`pattern => statement,`"""
        self.eat("pwease")
        if any(self.is_(w) for w in ("if", "whiwe", "for", "match")) or (
                self.is_("foweach") and self.toks[self.i + 1].value != ")"):
            node = self.statement()
            self.eat(",")
            return node
        node = self.simple()
        if not (self.eat(",") or self.eat(":3") or self.is_("}")):
            self.fail("put a ',' aftew this case")
        return node

    def pattern(self):
        """One pattern, or several: a | b"""
        pos = self.tok.pos
        first = self.one_pattern()
        if not self.is_("|"):
            return first
        alternatives = [first]
        while self.eat("|"):
            alternatives.append(self.one_pattern())
        return Node("POr", pos, items=alternatives)

    def one_pattern(self):
        pos = self.tok.pos
        if self.eat("NYone"):
            return Node("PNone", pos)
        if self.eat("("):
            items = self.comma_list(")", self.pattern)
            return items[0] if len(items) == 1 else Node("PTuple", pos, items=items)
        if self.tok.kind == "ident":
            name = self.name()
            if name == "_":
                return Node("PWild", pos)
            while self.eat("."):
                name += "." + self.name()
            if self.eat("("):
                return Node("PCtor", pos, name=name, args=self.comma_list(")", self.pattern))
            if "." not in name and self.eat(":"):  # `x: i32` for Any
                return Node("PType", pos, bind=name, type=self.type_())
            return Node("PCtor", pos, name=name, args=None)
        value = self.unary()
        if self.eat(".."):
            return Node("PRange", pos, low=value, high=self.unary())
        return Node("PLit", pos, value=value)

    # ---- expressions
    def expr(self, level=None):
        if level is None:
            return self.ternary()
        if level == len(BINARY):
            return self.cast()
        if level == 2 and self.is_("nyot"):
            pos = self.next().pos
            return Node("Unary", pos, op="not", value=self.expr(level))
        left = self.expr(level + 1)
        while self.tok.kind in ("op", "kw", "ident") and self.tok.value in BINARY[level]:
            if self.tok.value in COMPOUND and self.toks[self.i + 1].value == "=":
                break  # `x plus= 1`
            op = self.next()
            if op.value == "is":
                negate = bool(self.eat("nyot"))
                left = Node("Is", op.pos, value=left, type=self.type_(), negate=negate)
            else:
                left = Node("Binary", op.pos, op=op.value, left=left, right=self.expr(level + 1))
        return left

    def ternary(self):
        """value if condition ewse other"""
        node = self.coalesce()
        if self.is_("?"):
            pos = self.next().pos
            then = self.ternary()
            self.expect(":")
            return Node("Ternary", pos, cond=node, then=then, other=self.ternary())
        if not self.is_("if"):
            return node
        pos = self.next().pos
        cond = self.coalesce()
        self.expect("ewse")
        return Node("Ternary", pos, cond=cond, then=node, other=self.ternary())

    def coalesce(self):
        """maybe ?? fallback"""
        node = self.expr(0)
        if not self.is_("??"):
            return node
        pos = self.next().pos
        return Node("Coalesce", pos, value=node, other=self.coalesce())

    def cast(self):
        node = self.unary()
        while self.is_("as"):
            pos = self.next().pos
            node = Node("Cast", pos, value=node, type=self.type_())
        return node

    def unary(self):
        if self.is_("minyus"):
            pos = self.next().pos
            return Node("Unary", pos, op="minus", value=self.unary())
        if self.is_("bitnyot"):
            pos = self.next().pos
            return Node("Unary", pos, op="bitnyot", value=self.unary())
        return self.postfix()

    def args(self, close):
        old, self.no_struct = self.no_struct, False
        items = self.comma_list(close, self.expr)
        self.no_struct = old
        return items

    def postfix(self):
        node = self.primary()
        while True:
            pos = self.tok.pos
            if self.eat("("):
                node = Node("Call", node.pos, func=node, args=self.args(")"), purred=False)
            elif self.is_("*purrs*"):
                if node.kind != "Field" or not getattr(node, "grouped", False):
                    self.fail("'*purrs*' goes after a method in parentheses: (object.method) *purrs*")
                self.next()
                node = Node("Call", node.pos, func=node, args=[], purred=True)
            elif self.eat("["):
                old, self.no_struct = self.no_struct, False
                node = Node("Index", pos, value=node, index=self.expr())
                self.no_struct = old
                self.expect("]")
            elif self.eat("."):
                # t.0 is the first item of a tupwe
                name = str(self.next().value) if self.tok.kind == "int" else self.name()
                node = Node("Field", pos, value=node, name=name)
            elif self.is_("?") and not self.chooses():
                self.next()
                node = Node("Try", pos, value=node)
            else:
                return node

    def chooses(self):
        """Is this `?` the start of `? a : b`? Otherwise it passes an Err on."""
        depth = 0
        for token in self.toks[self.i + 1:]:
            value = token.value if token.kind in ("op", "end") else None
            if value in ("(", "[", "{"):
                depth += 1
            elif value in (")", "]", "}"):
                if not depth:
                    return False
                depth -= 1
            elif token.kind == "eof" or (not depth and value in (":3", ",", "=", "=>")):
                return False
            elif value == ":" and not depth:
                return True
        return False

    def new(self, pos):
        """nyew List<u8>.zewos(n) / nyew HashMap<K, V>() / nyew Cat(...)"""
        type_, method = self.type_(), None
        if self.eat("."):
            method = self.name()
        self.expect("(")
        return Node("New", pos, type=type_, method=method, args=self.args(")"))

    def lambda_(self, pos):
        self.expect("(")

        def param():
            ppos = self.tok.pos
            pname = self.name()
            return Node("Param", ppos, name=pname, type=self.type_() if self.eat(":") else None)

        params = self.comma_list(")", param)
        ret = self.type_() if self.eat("->") else None
        return Node("Lambda", pos, params=params, ret=ret, body=self.block())

    def placeholder(self, tokens):
        """Parse the expression inside {} with its own tokens."""
        saved = self.toks, self.i, self.no_struct
        self.toks, self.i, self.no_struct = tokens, 0, False
        node = self.expr()
        if self.tok.kind != "eof":
            self.fail(f"one expwession per {{}}, what is '{self.tok.value}' doing there")
        self.toks, self.i, self.no_struct = saved
        return node

    def primary(self):
        t = self.tok
        pos = t.pos
        if t.kind == "interp":
            self.next()
            if len(t.value) == 1 and isinstance(t.value[0], str):
                return Node("Str", pos, value=t.value[0])
            return Node("Interp", pos, parts=[p if isinstance(p, str) else self.placeholder(p) for p in t.value])
        if t.kind in ("int", "float", "str"):
            self.next()
            return Node(t.kind.title(), pos, value=t.value)
        if self.is_("Twue") or self.is_("Fawse"):
            return Node("Bool", pos, value=self.next().value == "Twue")
        if self.eat("NYone"):
            return Node("NoneLit", pos)
        if self.eat("fn"):
            return self.lambda_(pos)
        if t.kind == "ident" and t.value == "nyew" and self.toks[self.i + 1].kind == "ident":
            self.next()
            return self.new(pos)
        if t.kind == "ident":
            name = self.qualified()
            if self.is_("{") and not self.no_struct:
                self.next()

                def field():
                    fname = self.name()
                    self.expect(":")
                    return fname, self.expr()

                return Node("StructLit", pos, name=name, fields=self.comma_list("}", field))
            return Node("Name", pos, name=name)
        if self.eat("("):
            old, self.no_struct = self.no_struct, False
            node = self.expr()
            if self.eat(","):
                items = [node] + self.comma_list(")", self.expr)
                self.no_struct = old
                return Node("TupleLit", pos, items=items)
            self.no_struct = old
            self.expect(")")
            node.grouped = True
            return node
        if self.eat("["):
            if self.eat("]"):
                return Node("ListLit", pos, items=[])
            first = self.expr()
            if self.eat(";"):
                count = self.expr()
                self.expect("]")
                return Node("RepeatLit", pos, value=first, count=count)
            items = [first]
            if self.eat(","):
                items += self.args("]")
            else:
                self.expect("]")
            return Node("ListLit", pos, items=items)
        if self.eat("{"):
            def pair():
                key = self.expr()
                self.expect(":")
                return key, self.expr()

            return Node("MapLit", pos, pairs=self.comma_list("}", pair))
        self.fail(f"expected an expwession but found '{t.value}'")


def parse(module):
    """Fill module.items from module.source."""
    try:
        module.items = Parser(module).program()
    except RawrError as e:
        e.module = module
        raise
    except IndexError:
        raise RawrError("the file ends in the middle of something", module=module) from None
