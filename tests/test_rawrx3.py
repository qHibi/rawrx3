import os
import subprocess
import tempfile
import unittest

from rawrx3.cli import build_binary, find_cxx
from rawrx3.compiler import compile_source
from rawrx3.errors import RawrError

ROOT = os.path.join(os.path.dirname(__file__), "..")


def run(source, stdin="", path=None):
    with tempfile.TemporaryDirectory() as tmp:
        exe = os.path.join(tmp, "p")
        result = build_binary(compile_source(source, path), exe, find_cxx())
        if result.returncode:
            raise AssertionError(result.stderr)
        return subprocess.run([exe], input=stdin, capture_output=True, text=True, timeout=30)


class Programs(unittest.TestCase):
    def check(self, source, expected, stdin=""):
        p = run(source, stdin)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertEqual(p.stdout.splitlines(), expected)

    def test_strings(self):
        self.check('pwint("Really Large\\n\\"rl\\"", u"Really Large", uwu(u"roar")) :3',
                   ["Weawwy Wawge", '"ww" Really Large woaw'])

    def test_input_is_uwufied(self):
        self.check("pwint(wead_wine()) :3 pwint(wead_wine_waw()) :3", ["heww", "rawr"], "herl\nrawr\n")

    def test_left_to_right_and_short_circuit(self):
        self.check('''
            x: i32 = 1 :3
            fn bump() -> i32 { gwobaw x :3 x = 10 :3 wetuwn 5 :3 }
            fn boom() -> boow { panic("no") :3 }
            pwint(x pwus bump()) :3
            pwint(Fawse and boom(), Twue ow boom()) :3
        ''', ["6", "Fawse Twue"])

    def test_garbage_collector(self):
        self.check('''
            stwuct Node { next: Node? }
            fn make() {
                a = Node { next: None } :3
                b = Node { next: a } :3
                pwint(gc_wive()) :3
            }
            make() :3
            pwint(gc_wive()) :3
            k: Any = [1, 2] :3
            pwint(gc_wive()) :3
            k = 1 :3
            pwint(gc_wive()) :3
        ''', ["2", "0", "2", "1"])

    def test_generics_auto_and_methods(self):
        self.check('''
            stwuct Paiw<A, B> { a: A, b: B }
            impw<A, B> Paiw<A, B> {
                fn swap(sewf) -> Paiw<B, A> { wetuwn Paiw { a: sewf.b, b: sewf.a } :3 }
            }
            fn show(x: auto, y: auto) { pwint(x, y) :3 }
            fn fact<T>(n: T) -> T { if n <= 1 { wetuwn 1 :3 } wetuwn n muwtipwy fact(n minus 1) :3 }
            p = Paiw { a: 1, b: u"x" } :3
            pwint(p.swap()) :3
            show(1, u"two") :3
            big: u64 = 20 :3
            pwint(fact(big)) :3
        ''',
                   ["Paiw { a: x, b: 1 }", "1 two", "2432902008176640000"])

    def test_match_optional_try(self):
        self.check('''
            fn hawf(x: i32) -> i32? { if x moduwo 2 == 0 { wetuwn x divide 2 :3 } wetuwn None :3 }
            fn quawtew(x: i32) -> i32? { wetuwn hawf(hawf(x)?) :3 }
            pwint(quawtew(8), quawtew(6), quawtew(3)) :3
            match minus 1 {
                case minus 1 => pwint("yes") :3
                case _ => pwint("no") :3
            }
        ''', ["Some(2) None None", "yes"])

    def test_dyn_equality_and_is(self):
        self.check('''
            dyn Noise { fn go(sewf) -> i32 :3 }
            stwuct Cat { n: i32 }
            impw Noise fow Cat { fn go(sewf) -> i32 { wetuwn sewf.n :3 } }
            c = Cat { n: 4 } :3
            d: dyn Noise = c :3
            pwint(c == d, d == c, d is Cat, d.go()) :3
            match d { case k: Cat => pwint(k.n) :3 case _ => pass :3 }
        ''', ["Twue Twue Twue 4", "4"])

    def test_repeat_literals_are_independent(self):
        self.check("g = [[0; 2]; 2] :3 g[0][0] = 1 :3 pwint(g) :3", ["[[1, 0], [0, 0]]"])

    def test_runtime_panics(self):
        for source, message in [
            ("x: u8 = 200 :3 x = x pwus 100 :3", "ovewfwow"),
            ("x = 0 :3 pwint(1 divide x) :3", "zewo"),
            ("a: [i32; 2] = [0; 2] :3 i = 5 :3 a[i] = 1 :3", "out of bounds"),
            ('m = {u"a": 1} :3 m[u"b"] = 2 :3', "not in the HashMap"),
            ("x = 300 :3 y = x as u8 :3", "does not fit"),
        ]:
            with self.subTest(source=source):
                p = run(source)
                self.assertEqual(p.returncode, 101)
                self.assertIn(message, p.stderr)

    def test_examples(self):
        for name in os.listdir(os.path.join(ROOT, "examples")):
            path = os.path.join(ROOT, "examples", name)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(run(f.read(), path=path).returncode, 0, name)


class Closures(unittest.TestCase):
    check = Programs.check

    def test_captures_are_shared(self):
        self.check("""
            fn f(x: i32) {
                get = fn() -> i32 { wetuwn x :3 } :3
                x = 9 :3
                pwint(get()) :3
                set = fn() { x = 11 :3 } :3
                set() :3
                pwint(x) :3
            }
            f(1) :3
            fs: Wist<(fn() -> i32)?> = [None; 3] :3
            fow i in wange(3) { fs[i] = fn() { wetuwn i :3 } :3 }
            fow g in fs { pwint(g.unwwap()()) :3 }
        """, ["9", "11", "0", "1", "2"])

    def test_values_fields_and_nesting(self):
        self.check("""
            stwuct Op { go: fn(i32) -> i32 }
            fn addew(a: i32) -> fn(i32) -> fn(i32) -> i32 {
                wetuwn fn(b) { wetuwn fn(c) { wetuwn a pwus b pwus c :3 } :3 } :3
            }
            fn same<T>(x: T) -> T { wetuwn x :3 }
            o = Op { go: addew(1)(2) } :3
            h: fn(i32) -> i32 = same :3
            x: Any = h :3
            pwint(o.go(3), h(4), addew(1)(1)(1), x) :3
        """, ["6 4 3 <fn>"])


class Weakness(unittest.TestCase):
    check = Programs.check

    def test_weak_expires(self):
        self.check("""
            stwuct Cat { n: i32 }
            dyn Pet { fn id(sewf) -> i32 :3 }
            impw Pet fow Cat { fn id(sewf) -> i32 { wetuwn sewf.n :3 } }
            w: Weak<dyn Pet> = None :3
            pwint(w) :3
            {
                c = Cat { n: 7 } :3
                w = weak(c) :3
                pwint(w, w.upgwade().unwwap().id()) :3
            }
            pwint(w, w.upgwade(), gc_wive()) :3
        """, ["Weak(gone)", "Weak(awive) 7", "Weak(gone) None 0"])


class Impowts(unittest.TestCase):
    def project(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, text in files.items():
            path = os.path.join(tmp.name, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        main = os.path.join(tmp.name, "main.rawr")
        return files["main.rawr"], main

    def test_namespaces_and_order(self):
        source, path = self.project({
            "main.rawr": """
                impowt wib.a as x :3
                impowt b :3
                fwom b impowt Paiw, hits :3
                fn hewwo() -> i32 { wetuwn 1 :3 }
                fn bump() { gwobaw hits, x.n :3 hits = hits pwus 1 :3 x.n = 50 :3 }
                bump() :3
                p: Paiw<i32> = Paiw.new(3) :3
                q = x.Cat { n: 2 } :3
                pwint(hewwo(), x.hewwo(), b.hits, x.n, p, q.speak()) :3
            """,
            "wib/a.rawr": """
                pwint(u"woading a") :3
                n = 5 :3
                dyn Speak { fn speak(sewf) -> i32 :3 }
                stwuct Cat { n: i32 }
                impw Speak fow Cat { fn speak(sewf) -> i32 { wetuwn hewwo() :3 } }
                fn hewwo() -> i32 { wetuwn 2 :3 }
            """,
            "b.rawr": """
                impowt wib.a :3
                pwint(u"woading b") :3
                hits = a.n :3
                stwuct Paiw<T> { v: T }
                impw<T> Paiw<T> { fn new(v: T) -> Sewf { wetuwn Paiw { v: v } :3 } }
            """,
        })
        p = run(source, path=path)
        self.assertEqual(p.stdout.splitlines(),
                         ["woading a", "woading b", "1 2 6 50 Paiw { v: 3 } 2"], p.stderr)

    def test_import_errors(self):
        for files, message, where in [
            ({"main.rawr": "impowt nope :3"}, "unable to wead", "main.rawr"),
            ({"main.rawr": "impowt a :3", "a.rawr": "impowt main :3"}, "ciwcuwaw", "a.rawr"),
            ({"main.rawr": "fwom a impowt z :3", "a.rawr": ""}, "has no 'z'", "main.rawr"),
            ({"main.rawr": "impowt a :3", "a.rawr": 'x: i32 = u"s" :3'}, "mismatch", "a.rawr"),
            ({"main.rawr": "impowt a :3", "a.rawr": "x = 1"}, "missing", "a.rawr"),
        ]:
            with self.subTest(message=message):
                source, path = self.project(files)
                with self.assertRaises(RawrError) as ctx:
                    compile_source(source, path)
                self.assertIn(message, ctx.exception.msg)
                self.assertIn(where + ":1:", ctx.exception.render(source, path))


class CompileErrors(unittest.TestCase):
    def test_errors(self):
        for source, message in [
            ("color = 1 :3", "'cowow'"),
            ("def f() {}", "'fn'"),
            ("x = 1 + 2 :3", "pwus"),
            ("x = 1", "missing ':3'"),
            ('x: i32 = u"a" :3', "type mismatch"),
            ("a: i32 = 1 :3 b: i64 = 2 :3 c = a pwus b :3", "matching types"),
            ("x: u8 = 256 :3", "does not fit"),
            ("x: u7 = 1 :3", "unknown type"),
            ("x = None :3", "can't infew"),
            ("g = 1 :3 fn f() { g = 2 :3 }", "gwobaw g"),
            ("fn f(x: i32) -> i32 { if x > 0 { wetuwn 1 :3 } }", "evewy path"),
            ("x: i32? = None :3 match x { case None => pass :3 }", "covew"),
            ("x = fn(a) { } :3", "annotate"),
            ("x: Weak<i32> = None :3", "wefewence type"),
            ("x = 1 :3 x() :3", "can't be called"),
            ("fn f() { g = fn() { bweak :3 } :3 }", "outside of a loop"),
            ("bweak :3", "outside of a loop"),
            ("fn f() -> Wesuwt<i32, stw> { wetuwn Ok(1) :3 } f() :3", "ignowed"),
            ("stwuct A {} dyn D { fn f(sewf) :3 } impw D fow A {}", "exactwy"),
            ("stwuct A<T> { n: A<Wist<T>>? } x: A<i32>? = None :3", "genewic"),
        ]:
            with self.subTest(source=source):
                with self.assertRaises(RawrError) as ctx:
                    compile_source(source)
                self.assertIn(message, ctx.exception.msg)


if __name__ == "__main__":
    unittest.main()
