<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.png">
  <img alt="rawrx3 logo" src="assets/logo-light.png" width="180">
</picture>

# rawrx3

**A smol, statically typed, C-style programming language that is extremely uwu.**

![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Compiles to C++17](https://img.shields.io/badge/compiles_to-C%2B%2B17-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![Files: .rawr](https://img.shields.io/badge/files-.rawr-ff69b4?style=for-the-badge)
![Uwu: extremely](https://img.shields.io/badge/uwu-extremely-c77dff?style=for-the-badge)

![Last commit](https://img.shields.io/github/last-commit/qHibi/rawrx3?style=flat-square&color=ff69b4)
![Code size](https://img.shields.io/github/languages/code-size/qHibi/rawrx3?style=flat-square&color=c77dff)
![Stars](https://img.shields.io/github/stars/qHibi/rawrx3?style=flat-square&color=ffb703)

[Quick stawt](#-quick-stawt) • [The wuwes](#-the-wuwes) • [Types](#-types) • [Language touw](#-language-touw) • [Tests](#-tests)

</div>

---

The compiler is written in Python, turns `.rawr` files into C++17, and builds them with your C++ compiler.

```rust
// hewwo.rawr
pwint("Hello World") :3     // Hewwo Wowwd
pwint(u"Hello World") :3    // Hello World
```

## 🚀 Quick stawt

> [!IMPORTANT]
> Needs **Python 3.8+** and **g++ or clang++**. MSVC is not supported; on Windows use MinGW-w64.

```sh
git clone https://github.com/qHibi/rawrx3
cd rawrx3
python -m rawrx3 run examples/tour.rawr
```

| Command | What it does |
|---|---|
| `python -m rawrx3 run file.rawr` | compile and run |
| `python -m rawrx3 build file.rawr -o out` | build an executable |
| `python -m rawrx3 emit file.rawr` | show the generated C++ |
| `python -m rawrx3 check file.rawr` | type check only |

Pick a compiler with `--cxx` or the `CXX` environment variable.

## 📜 The wuwes

> [!WARNING]
> **No `l` or `r` in any name.** Variables, functions, types, fields and keywords must use `w`. The compiler suggests the fix. Strings and comments are exempt.

**Statements end with `:3`** (optional after a `}`). Newlines don't matter.
Because `:3` is one token, write map entries with a space: `{k: 3}`.

**Strings are uwufied**: `"really"` is `weawwy`. Use `u"really"` to keep it.
Escapes like `\n` and `\r` are not affected. `wead_wine()` uwufies input too;
`wead_wine_waw()` does not.

**Operators** are words: `pwus`, `minus`, `muwtipwy`, `divide`, `moduwo`.
Also `and`, `ow`, `not`, `in`, `is`, `as`, and `== != < > <= >=`.

**Keywords**: `fn stwuct dyn impw if ewif ewse whiwe fow in match case wetuwn
bweak continue pass gwobaw assewt impowt fwom as Twue Fawse None`

## 🧩 Types

| Type | Meaning |
|---|---|
| `i8` `i16` `i32` `i64` `i128`, `u8` … `u128` | integers; overflow panics |
| `f32` `f64` | floats |
| `boow`, `stw` | booleans, strings |
| `T?` | `T` or `None`; `Some(x)` wraps |
| `[T; N]` | array, size part of the type |
| `Wist<T>` | list, size chosen at runtime, then fixed |
| `HashMap<K, V>` | keys fixed at creation, values can change |
| `Wesuwt<T, E>` | `Ok(x)` or `Eww(e)` |
| `Any` | holds anything; get it back with `as`, `is` or `match` |
| `auto` | infer it (also makes a parameter generic) |
| `dyn Name` | any stwuct implementing that dyn |
| `fn(A) -> R` | function or cwosuwe |
| `Weak<T>` | wefewence that does not keep `T` alive |

There are no implicit number conversions; use `as` (checked at runtime).

## 🗺️ Language touw

### 📦 Variables and functions

```rust
x = 1 :3                 // infewwed (i32)
y: u64 = 10 :3
z: auto = "hi" :3
hits: i32 = 0 :3         // top level variables are gwobaws

fn bump(by: i32) -> i32 {
    gwobaw hits :3       // needed to change a gwobaw
    hits = hits pwus by :3
    wetuwn hits :3
}
```

Top level statements run first, then `main()` if you defined one.

### 🔀 Contwow fwow

```rust
if x > 0 { } ewif x == 0 { } ewse { }
whiwe x < 10 { x = x pwus 1 :3 }
fow i in wange(0, 10) { }        // or wange(end), wange(a, b, step)
fow item in [1, 2, 3] { }        // awways, wists, HashMap keys

match vawue {
    case 1 => pwint("one") :3
    case _ => { pwint("other") :3 }
}
```

Patterns: literals, `_`, `None`, `Some(x)`, `Ok(x)`, `Eww(e)`, `x: Type`
(for `Any` and `dyn`). A match must cover every case.

### 🐱 Cwasses

```rust
dyn Speak { fn speak(sewf) -> stw :3 }

stwuct Cat { name: stw }

impw Cat {
    fn new(name: stw) -> Sewf { wetuwn Cat { name: name } :3 }
}

impw Speak fow Cat {
    fn speak(sewf) -> stw { wetuwn sewf.name pwus " says meow" :3 }
}

pet: dyn Speak = Cat.new("Mimi") :3
```

### 🧬 Genewics and ewwows

```rust
stwuct Box<T> { v: T }
impw<T> Box<T> { fn get(sewf) -> T { wetuwn sewf.v :3 } }
fn biggest<T>(a: T, b: T) -> T { if a > b { wetuwn a :3 } wetuwn b :3 }

fn safe_div(a: i32, b: i32) -> Wesuwt<i32, stw> {
    if b == 0 { wetuwn Eww("divided by zero") :3 }
    wetuwn Ok(a divide b) :3
}

fn twice(a: i32, b: i32) -> Wesuwt<i32, stw> {
    q = safe_div(a, b)? :3       // ? passes the Eww up
    wetuwn safe_div(q, b) :3
}
```

Generics are monomorphized, so a generic body is type checked when it is used.

### 🧰 Buiwt-ins

`pwint`, `stw`, `wen`, `uwu`, `panic`, `wead_wine`, `wead_wine_waw`, `wange`,
`gc_wive` (number of live heap objects), `weak`.

Methods: `.has(x)` (wists, awways, HashMaps), `.get(k)` (HashMap, gives `V?`),
`.unwwap()`, `.unwwap_ow(x)`, `.is_some()` (`T?`), `.is_ok()` (`Wesuwt`).

### 📥 Impowts

`shapes.rawr`:

```rust
stwuct Box { w: i32 }
fn doubwe(x: i32) -> i32 { wetuwn x muwtipwy 2 :3 }
```

another file in the same folder:

```rust
impowt shapes :3              // shapes.doubwe(1), shapes.Box { w: 1 }
impowt wib.math as m :3       // wib/math.rawr, used as m.something
fwom shapes impowt Box, doubwe :3
```

Impowts go at the top and are found relative to the importing file. Each file
has its own names. A file's top level statements run once, before those of the
files that impowt it. Ciwcular impowts are an error. File names used in an
`impowt` must be uwu too.

### 🎁 Cwosuwes

```rust
fn make_countew() -> fn() -> i32 {
    count = 0 :3
    wetuwn fn() {
        count = count pwus 1 :3
        wetuwn count :3
    } :3
}
next = make_countew() :3
pwint(next(), next()) :3      // 1 2
```

A function type is `fn(A, B) -> R`; write `(fn() -> R)?` for a nullable one.
Parameter and return types may be left out when they can be infewwed. Cwosuwes
share the variables they capture, so both sides see changes. Named functions can
be passed as values too.

### 🔗 Weak pointews

```rust
stwuct Node { pawent: Weak<Node>, kid: Node? }

mom = Node { pawent: None, kid: None } :3
kid = Node { pawent: weak(mom), kid: None } :3
mom.kid = kid :3             // no cycle: the back link is weak

match kid.pawent.upgwade() {  // gives Node?, None once mom is gone
    case Some(p) => pwint("has a pawent") :3
    case None => pwint("owphan") :3
}
```

`Weak<T>` works for stwucts, dyns, wists, awways and HashMaps.

### 🧠 Memowy

Strings are values. Structs, arrays, lists, maps, closures and `Any` are freed
by reference counting. **Strong reference cycles are not collected**: use
`Weak<T>` for back links. A closure stored in a variable or field that it also
captures is a cycle too; set it to something else when you are done.

### 🚧 Cuwwent wimits

No bound methods as values (wrap them: `fn() { obj.go() :3 }`), generic `dyn`,
or generic bounds. Deep recursion can overflow the native stack.

## 🧪 Tests

```sh
python -m unittest discover -s tests -t .
```

---

<div align="center">

made with `:3`

</div>
