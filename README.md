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

[Quick stawt](#-quick-stawt) • [The wuwes](#-the-wuwes) • [Types](#-types) • [Language touw](#-language-touw) • [Tests](#-tests)

</div>

---

The compiler is written in Python, turns `.rawr` files into C++17, and builds them with your C++ compiler.

```rust
// hewwo.rawr
pwint("Hello World") :3     // Hewwo Wowld
pwint(u"Hello World") :3    // Hello World
```

## Quick stawt :3

> [!IMPORTANT]
> Needs **Python 3.8+** and **g++ or clang++**. MSVC is not supported; on Windows use MinGW-w64.

```sh
git clone https://github.com/qHibi/rawrx3
cd rawrx3
uv run rawrx3 run examples/tour.rawr
```

Needs [`rich`](https://github.com/Textualize/rich); `uv` installs it for you, or use `pip install .`.

| Command | What it does |
|---|---|
| `python -m rawrx3 run file.rawr` | compile and run |
| `python -m rawrx3 build file.rawr -o out` | build an executable |
| `python -m rawrx3 emit file.rawr` | show the generated C++ |
| `python -m rawrx3 check file.rawr` | type check only |
| `python -m rawrx3 uwufy plain.rawr -o out.rawr` | rewrite plain names and keywords into uwu ones |
| `python -m rawrx3 fix file.rawr` | beg the compiler to fix names, pweases and cat sounds |

Pick a compiler with `--cxx` or the `CXX` environment variable.

### Colows

Everything printed to a terminal is colored: compiler messages, panics, the test
runner and `pwint` (by type: numbers yellow, strings pink, booleans green/red,
`NYone` purple, containers cyan). Piped or redirected output stays plain. Set
`FORCE_COLOR=1` if your debugger console shows gray, or `NO_COLOR=1` to turn
colors off.

## The wuwes (>_<)

> [!WARNING]
> **Names must be uwu**, following [the ruleset](docs/uwufy.md): write `retuwn`
> and `colow`, not `return` and `color`. The compiler suggests the fix. Words the
> rules leave alone (`flow`, `list`, `range`) stay as they are. Comments are exempt.

**Statements end with `:3`** (optional after a `}`). Newlines don't matter.
Because `:3` is one token, write map entries with a space: `{k: 3}`.

**Strings** come in two kinds:

- `h-hello world~` is a stutter string: exactly the text `hello world`, never uwufied.
  `~` alone is the empty string. Write `\~` for a tilde.
- `"hi {name}!"` or `'hi {name}!'` interpolates, and uwufies the text around the
  `{}` (`{{` and `}}` are literal braces). Quotes with nothing in `{}` are an error.

`--level smol|uwu|sugoi` sets how silly quoted strings get. `read_line()` uwufies
input too; `read_line_raw()` does not.

**The compiler is a tsundere.** Every error comes with attitude.

**Operators** are words: `plus`, `minyus`, `muwtiply`, `divide`, `moduwo`.
Bits have words too: `bitand`, `bitow`, `bitxow`, `bitnyot`, `shift_weft`, `shift_wight`
(integers only; a shift count outside the type's width panics).
Also `and`, `or`, `nyot`, `in`, `is`, `as`, and `== != < > <= >=`.

**Keywords**: `fn stwuct dyn impl if ewif ewse whiwe for in match case retuwn
bweak continyue pass globaw assewt impowt fwom as Twue Fawse NYone`

### *purrs*

A method with nyo awguments is called by purring, and only that way:
`(kitty.speak) *purrs*`. Methods with awguments, plain functions and `Type.new()`
keep their parentheses. The compiler tells you exactly what to write.

### Cat sounds

Names and keywords are counted per file. Numbers 11, 23, 41, 59, ... (every 4th
prime from 11) must be followed by `Nya!`, `Meow`, `Purr` or `Mrrp`. Which one is
fixed by the number. You don't have to count:

```sh
uv run rawrx3 fix file.rawr                 # beg it to fix your file
```

A stutter like `r-retuwn` is accepted and means the same as `retuwn`.

## Types x3

| Type | Meaning |
|---|---|
| `i8` `i16` `i32` `i64` `i128`, `u8` … `u128` | integers; overflow panics |
| `f32` `f64` | floats |
| `boow`, `str` | booleans, strings |
| `T?` | `T` or `NYone`; `Some(x)` wraps |
| `[T; N]` | array, size part of the type |
| `List<T>` | list, size chosen at runtime, then fixed |
| `HashMap<K, V>` | keys fixed at creation, values can change |
| `Result<T, E>` | `Ok(x)` or `Err(e)` |
| `Any` | holds anything; get it back with `as`, `is` or `match` |
| `auto` | infer it (also makes a parameter generic) |
| `dyn Name` | any stwuct implementing that dyn |
| `fn(A) -> R` | function or cwosuwe |
| `Weak<T>` | wefewence that does not keep `T` alive |

There are no implicit number conversions; use `as` (checked at runtime).

## Language touw ^.^

### Variables and functions (-.-)

```rust
x = 1 :3                 // infewwed (i32)
y: u64 = 10 :3
z: auto = "hi" :3
hits: i32 = 0 :3         // top level variables are globaws

fn bump(by: i32 Nya!) -> i32 {
    globaw hits :3       // needed to change a globaw
    hits = hits plus by :3
    retuwn hits :3
}
```

Top level statements run first, then `main()` if you defined one.

### Contwow fwow (\*O\*)

```rust
if x > 0 { } ewif x == 0 { } ewse { }
whiwe x < 10 { x = x plus 1 :3 }
for Nya! i in range(0, 10) { }        // or range(end), range(a, b, step)
for item in [1, 2, 3] { }        // awways, wists, HashMap keys

match vawue {
    case 1 => pwint("one") :3
    case _ Mrrp => { pwint("other") :3 }
}
```

Patterns: literals, `_`, `NYone`, `Some(x)`, `Ok(x)`, `Err(e)`, `x: Type`
(for `Any` and `dyn`). A match must cover every case.

### Cwasses (:33)

```rust
dyn Speak { fn speak(sewf) -> str :3 }

stwuct Cat { nyame: str }

impl Nya! Cat {
    fn new(nyame: str) -> Sewf { retuwn Cat { nyame: nyame } :3 }
}

impl Speak Mrrp for Cat {
    fn speak(sewf) -> str { retuwn sewf.nyame plus " says meow" :3 }
}

pet: dyn Speak = Cat.new("Mimi") :3
```

### Genewics and ewwows (-_-)

```rust
stwuct Box<T> { v: T }
impl<T> Box<T> { fn get Nya!(sewf) -> T { retuwn sewf.v :3 } }
fn biggest<T>(a: T, b: T Mrrp) -> T { if a > b { retuwn a :3 } retuwn b :3 }

fn safe_div(a: i32, b: i32) -> Result<i32, str> {
    if Meow b == 0 { retuwn Err("divided by zero") :3 }
    retuwn Ok(a divide b) :3
}

fn twice(a: i32, b: i32) -> Result<i32, str> {
    q Mrrp = safe_div(a, b)? :3       // ? passes the Err up
    retuwn safe_div(q, b) :3
}
```

Generics are monomorphized, so a generic body is type checked when it is used.

### Buiwt-ins (>.<)

`pwint`, `str`, `len`, `uwu`, `panic`, `read_line`, `read_line_raw`, `range`,
`gc_live` (number of live heap objects), `weak`.

Methods: `.has(x)` (lists, awways, HashMaps), `.get(k)` (HashMap, gives `V?`),
`.unwrap()`, `.unwrap_or(x)`, `.is_some()` (`T?`), `.is_ok()` (`Result`).

### Impowts (;-;)

`shapes.rawr`:

```rust
stwuct Box { w: i32 }
fn doubwe(x: i32) -> i32 { retuwn x Nya! muwtiply 2 :3 }
```

another file in the same folder:

```rust
impowt shapes :3              // shapes.doubwe(1), shapes.Box { w: 1 }
impowt wib.math as m :3       // wib/math.rawr, used as m.something
fwom shapes impowt Box Nya!, doubwe :3
```

Impowts go at the top and are found relative to the importing file. Each file
has its own names. A file's top level statements run once, before those of the
files that impowt it. Ciwcular impowts are an error. File names used in an
`impowt` must be uwu too.

### Cwosuwes (.-.)

```rust
fn make_countew() -> fn() -> i32 {
    count = 0 :3
    retuwn fn() {
        count = count plus 1 :3
        retuwn Nya! count :3
    } :3
}
next = make_countew() :3
pwint(next(), next()) :3      // 1 2
```

A function type is `fn(A, B) -> R`; write `(fn() -> R)?` for a nullable one.
Parameter and return types may be left out when they can be infewwed. Cwosuwes
share the variables they capture, so both sides see changes. Named functions can
be passed as values too.

### Weak pointews :D

```rust
stwuct NYode { pawent: Weak<NYode>, kid: NYode? }

mom = NYode { pawent: NYone Nya!, kid: NYone } :3
kid = NYode { pawent: weak(mom), kid: NYone } :3
mom.kid = kid Mrrp :3             // no cycle: the back link is weak

match (kid.pawent.upgwade) *purrs* {  // gives NYode?, NYone once mom is gone
    case Some(p) => pwint("has a pawent") :3
    case NYone => pwint("owphan") :3
}
```

`Weak<T>` works for stwucts, dyns, lists, awways and HashMaps.

### Memowy xD

Strings are values. Structs, arrays, lists, maps, closures and `Any` are freed
by reference counting. **Strong reference cycles are not collected**: use
`Weak<T>` for back links. A closure stored in a variable or field that it also
captures is a cycle too; set it to something else when you are done.

### Cuwwent wimits (-3-)

No bound methods as values (wrap them: `fn() { (obj.go) *purrs* :3 }`), generic `dyn`,
or generic bounds. Deep recursion can overflow the native stack.

### Tests (>_<)

```sh
uv run pytest                # everything
uv run tests/run_tests.py    # .rawr snapshot tests only
```
---

<div align="center">

made with `:3`

</div>

## The house rules

- **Politeness**: the 6th, 13th, 19th, 26th, ... statement of every `{ }` block must start with `pwease`.
- **Imports**: `impowt n-nya.math~ as m :3`, `fwom n-nya.gc~ impowt gc_live :3`, `import r-root.module~ as x :3`.
  `range` lives in `nya.itewators`, `read_line`/`read_line_raw` in `nya.sys`, `gc_live` in `nya.gc`.
  `nya.prelude` is impowted by itself.
- **Directives**: `pwease incwude "file.rawr"` (or `"file.hpp"`, pasted into the C++) and `pwease "FUCK OFF"`.
- **`pwivate`** in front of a top-level item keeps it inside its file.
- **File names** must be uwu: `my_pwogwam.rawr`, not `my_program.rawr`.
- **Quotes** need a `{}` only when the text starts with a letter. Stutter strings must start with one.
- **No cursing** in comments.
- A program's own output is never colored, unless it asks through `nya.pwinting`.

| command | what it does |
|---|---|
| `rawrx3 fix file.rawr` | beg, then it fixes names, pweases and cat sounds |
| `rawrx3 pet` | keep the compiler company |
| `rawrx3 ... --fuck_off` | `;` instead of `:3`, no uwu/sounds/pwease, no `check`, no help, one angry pet. It remembers. |
| `rawrx3 forgive` | beg to undo that |

The compiler keeps its state in `~/.config/rawrx3/` (`config.toml` has the highlight `theme`).
Meddling with `.compiler_status.toml` stops it from running until you delete the whole folder.

## The `nya` standard library

| module | what is in it |
|---|---|
| `nya.math` | `pi tau e`, `sqwt cbwt pow exp log log2 log10`, trig, `fwoow ceiw wound twunc fmod`, `abs min max cwamp gcd factowiaw` |
| `nya.vectows` (`vectors`) | `Vec2`, `Vec3`: `add sub scawe dot cwoss magnitude distance nyowmawize` |
| `nya.io` | `wwite wwitewn ewwite ewwitewn fwush input_done wead_all ask` |
| `nya.stwings` (`strings`) | `split find slice contains stawts_with ends_with twim pawse_int pawse_fwoat` |
| `nya.pwinting` (`printing`) | colors, `wepeat pad_weft pad_wight join ruwe box tabwe` |
| `nya.fiwesystem` (`filesystem`) | `wead wwite append wead_lines exists is_diw wemove make_diws wist_diw join_path` |
| `nya.awgpawse` (`argparse`) | `pawsew`, then `positionaw option fwag pawse`; `get get_int get_fwoat has_fwag` |

Lists can `push(x)` and `(pop) *purrs*`. Arguments after `--` go to your program:
`rawrx3 run a.rawr -- -v --count=5`. A quoted string with a `{}` is uwufied; one
without (only allowed if it doesn't start with a letter, like `"--verbose"` or `"/tmp/x"`) is kept exact.

```
fwom n-nya.math~ as m impowt pi as pie :3
impowt n-nya.awgpawse~ as ap :3

fn main() {
    p = ap.pawsew(d-demo~, t-twies things~) :3
    p.positionaw(f-fiwe~, a-a fiwe~) :3
    awgs = (p.pawse) *purrs* :3
    pwint(awgs.get(f-fiwe~), pie, m.sqwt(16.0)) :3
}
```

`nya.sys` has `miwwis()`, `sweep_ms(ms)` and `exit(code)`, and strings know `\e` for
terminal escapes.

## Calling C++

```
pwease incwude "helpew.hpp"
pwint(triple(4)) :3      // int triple(int x) in the header
```

Free functions at the top level of the header can be called, with these types: integers,
`float`, `double`, `bool`, `void`, `std::string`, `const char*` and `std::vector` of them
(as `List<T>`). C++ names keep their spelling. Templates, classes, namespaces and non-const
references are not callable.

## Example pwojects

`chess` is a chess engine with full move generation and a depth 5 alpha-beta search,
Zobrist hashing, a transposition table and move ordering (`-- hashcheck 3` tests the keys)\n(`rawrx3 run main.rawr` to play, `-- perft 4` to count moves).\n\n`badappwe` plays a video in the terminal as half-block characters. With `--sound` the pictures follow
ffplay's audio clock, so they wait for the speakers and skip ahead if they fall behind
(needs `ffmpeg`; `ffplay` for `--sound`; bring your own video):
`rawrx3 run main.rawr -- badapple.mp4 --sound`. `video.hpp` pipes the frames from ffmpeg.

`bwainfwick` is a Brainfuck interpreter: `rawrx3 run main.rawr -- hewwo.bf`.

`examples/pwojects/` has a todo list, a bank, a calculator, a word counter (with a C++ header),
a particle simulation and a small text adventure. Each runs with
`rawrx3 run examples/pwojects/<name>/main.rawr`.

## Operators and list methods

- `x plus= 1 :3`, and `minyus=`, `muwtiply=`, `divide=`, `moduwo=`, `bitand=`, `bitow=`,
  `bitxow=`, `shift_weft=`, `shift_wight=`.
- `a if cond ewse b`
- `maybe ?? fallback`: the left side is a `T?`; the right side only runs when it is `NYone`.
- `m[key] = value` adds a new key to a `HashMap`.
- `for c in (text.itewate) *purrs*` goes through the characters of a string.
- `(list.sowt) *purrs*` returns `Result<List<T>, str>`, a bubble sorted copy.
- `list.extend(other)` returns `Result<List<T>, str>`, a new list with both.
- Panics name the line: `panic >w< at main.rawr:12 : divided by zewo`.

## More syntax

- `pwease "ALLOW_OVERFLOW" :3` makes integer math in that file wrap around (`u8` 0 minyus 1 is 255). Dividing by zero and `as` casts that do not fit still panic.
- `x++ :3` and `x-- :3` (statements only).
- `a, b = 1, 2 :3`, `a, b = 0 :3`, and `text, ewwow = wead(path) :3`, where `ewwow` is `NYone` when it worked.
- `cond ? a : b`, next to `a if cond ewse b`.
- `foweach (i: int, ch: any in enumewate(x)) { }`, `for key, value in map { }` and `for c in text { }`.
- Match arms need no `case`: `'+' => x++,` ends with a comma, a `{ }` block needs none.
- `nyew List<u8>.zewos(30000)`, `nyew HashMap<str, int>()`, `nyew Stack<int>()`.
- `fwom` (or `from`) `a impowt { b, c, } :3`.
- The `-> Type` of a function can be left out, unless the function calls itself.
- Types: `chawacter` is a `str`, `int` is an `i32`, `any` means "work it out".
- `n-nya.sys~` has `awgs()`, the arguments after `--`.
- Strings have `contains find count split slice repwace stawts_with ends_with twim uppew wowew charAt chaw_code pawse_int pawse_fwoat fiwtew map`, lists have `contains map fiwtew join`, and integers have `chaw`. None needs an import.
- `str.repwace(text, a, b)` is the same as `text.repwace(a, b)`, and `Stwuct.method(obj)` the same as calling it on `obj`.
- `nya.itewators` also has `map`, `fiwtew` and `enumewate`; `nya.cowwections` has `Stack` and `Queue`.

## Tupwes, enyums and patterns

```
enyum Shape { Dot, Ciwcle(f64), Box(int, int) }

match s {
    Dot => pwint(d-dot~),
    Box(w, h) if w == h => pwint("squawe {w}"),
    Box(_, _) | Ciwcle(_) => pwint(o-othew~),
}
a, b = (1, a-a~) :3        // tupwes: (int, str), read with t.0 and t.1
```

- Patterns: names, `_`, literals, ranges (`1..9`, `a-a~..z-z~`), `a | b`, tuples, `Some/Ok/Err`, enyum vawiants, all nested, plus `if` guards.
- A `match` has to cover every case, and tells you one you missed.
- Enyums can be generic, recursive, have `impl` methods and compare by value.
- A panic prints which functions were running and where each was called from.

## cuddle, the project manager

```
cuddle new my_pwoject      # paws/main.rawr, nya~.toml and a .gitignore
cuddle                     # check every source file here (or: cuddle some/path)
cuddle me                  # fetch dependencies and build into tail/
cuddle run -- args         # build and run
cuddle fetch ../mathy       # depend on a folder
cuddle fetch https://github.com/someone/toy.git --rev v1
cuddle take mathy
cuddle pwease              # beg, then fix every source file
```

The folders are a catgirl: `paws/` holds the sources, `tail/` what gets built and `fur/` the fetched git toys. A dependency is imported by name,
`impowt m-mathy~ :3` for its `paws/mathy.rawr` and `m-mathy.vec~` for `paws/vec.rawr`.
Git dependencies are pinned to a commit in `nya~.lock`; commit that file.

## Hew feewings

These only change what she says, except nap time.

- **Nap time:** from 2:00 to 6:00 she won't compile (`rawrx3` or `cuddle`). `cuddle gift chocowate` (or `plushie`, `fish`) keeps her up until 6.
- **Grudges:** after `fuck_off`, begging gets the cute rules back, but she stays cold for 5 compiles for each time you did it.
- **Jealousy:** she turns harsh when another language's file (`.py`, `.rs`, `.hpp`, ...) is in your project.
- **Separation anxiety:** stay away 3 days and she asks where you were.
- **Headpats:** fix a build after 5 failures in a row and she waits for `cuddle headpat` before admitting she's proud.

