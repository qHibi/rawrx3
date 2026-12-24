# rawrx3

A smol, statically typed, C-style programming language that is extremely uwu.
The compiler is written in Python, turns `.rawr` files into C++17, and builds
them with your C++ compiler.

```
// hewwo.rawr
pwint("Hello World") :3     // Hewwo Wowwd
pwint(u"Hello World") :3    // Hello World
```

## Usage

Needs Python 3.8+ and **g++ or clang++** (MSVC is not supported; on Windows use MinGW-w64).

```sh
python -m rawrx3 run examples/tour.rawr        # compile and run
python -m rawrx3 build examples/tour.rawr -o tour
python -m rawrx3 emit examples/tour.rawr       # show the generated C++
python -m rawrx3 check examples/tour.rawr      # type check only
```

Pick a compiler with `--cxx` or the `CXX` environment variable.

## The wuwes

**Statements end with `:3`** (optional after a `}`). Newlines don't matter.
Because `:3` is one token, write map entries with a space: `{k: 3}`.

**No `l` or `r` in any name.** Variables, functions, types, fields and keywords
must use `w`. The compiler suggests the fix. Strings and comments are exempt.

**Strings are uwufied**: `"really"` is `weawwy`. Use `u"really"` to keep it.
Escapes like `\n` and `\r` are not affected. `wead_wine()` uwufies input too;
`wead_wine_waw()` does not.

**Operators** are words: `pwus`, `minus`, `muwtipwy`, `divide`, `moduwo`.
Also `and`, `ow`, `not`, `in`, `is`, `as`, and `== != < > <= >=`.

**Keywords**: `fn stwuct dyn impw if ewif ewse whiwe fow in match case wetuwn
bweak continue pass gwobaw assewt Twue Fawse None`

## Types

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

There are no implicit number conversions; use `as` (checked at runtime).

## Variables and functions

```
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

## Contwow fwow

```
if x > 0 { } ewif x == 0 { } ewse { }
whiwe x < 10 { x = x pwus 1 :3 }
fow i in wange(0, 10) { }        // or wange(end), wange(a, b, step)
fow item in [1, 2, 3] { }        // awways, wists, HashMap keys

match value {
    case 1 => pwint("one") :3
    case _ => { pwint("other") :3 }
}
```

Patterns: literals, `_`, `None`, `Some(x)`, `Ok(x)`, `Eww(e)`, `x: Type`
(for `Any` and `dyn`). A match must cover every case.

## Cwasses

```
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

## Genewics and ewwows

```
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

## Buiwt-ins

`pwint`, `stw`, `wen`, `uwu`, `panic`, `wead_wine`, `wead_wine_waw`, `wange`,
`gc_wive` (number of live heap objects).

Methods: `.has(x)` (wists, awways, HashMaps), `.get(k)` (HashMap, gives `V?`),
`.unwwap()`, `.unwwap_ow(x)`, `.is_some()` (`T?`), `.is_ok()` (`Wesuwt`).

## Memowy

Strings are values. Structs, arrays, lists, maps and `Any` are shared
references, freed by a reference counting garbage collector. **Reference cycles
are not collected**, so break them yourself (set a field to `None`).

## Cuwwent wimits

No modules or imports, closures, first class functions, generic `dyn`, or
generic bounds. Deep recursion can overflow the native stack.

## Tests

```sh
python -m unittest discover -s tests -t .
```
