# rawrx3 Kawaii UwU Sugoi Preprocessor Ruleset

This specification defines the deterministic, readability-first transformation pipeline for converting source code identifiers and keywords (`CNAME` and `KEYWORD` tokens) into `rawrx3` kawaii uwu sugoi style. Every step produces identical output for identical input without randomness.

## 1. Tokenization & Non-Identifier Guards

Scan the input stream into four token kinds before applying any rewrite:

| Token Kind | Pattern | Action |
| :--- | :--- | :--- |
| `COMMENT` | `//[^\n]*` or `/\*[\s\S]*?\*/` | Emit unchanged |
| `STRING` | Double- or single-quoted literal with backslash escapes | Emit unchanged |
| `IDENT` | `[A-Za-z_][A-Za-z0-9_]*` (covers both `CNAME` and `KEYWORD`) | Run Steps 2–5 |
| `OTHER` | Operators, punctuation, numbers, whitespace, URLs/paths split by punctuation | Emit unchanged |

If integrating directly with a lexer that already emits typed tokens, run Steps 2–5 only on `CNAME` and `KEYWORD` tokens and emit every other token untouched.

## 2. Identifier Splitting (`snake_case` & `camelCase`)

Split each `IDENT` token into word pieces before rewriting, then rejoin with the original separators so word boundaries remain clear:

1. Split on `_`, keeping empty segments (such as leading or trailing underscores) in place.
2. For each non-empty segment, match sub-tokens with `[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[0-9]+`.
3. If joining the matched sub-tokens reproduces the segment verbatim, transform each alphabetic sub-token independently in Step 3. Otherwise, pass the whole segment to Step 3.
4. Rejoin sub-tokens directly and rejoin underscore segments with `_`.

## 3. Per-Word Rewrite Pipeline

Run the following rules in strict order on each alphabetic sub-token `word`. Non-alphabetic pieces (such as digits) are returned unchanged.

### Step 3.1: Whole-Word Dictionary (Early Exit)

Check `word.lower()` against the fixed high-recognition lookup table. When matched, mirror the source casing (`ALL CAPS`, `Title Case`, or `lowercase`) and return immediately so later rules never double-mutate the replacement:

| Input | Output |
| :--- | :--- |
| `you` | `chu` |
| `your` | `chur` |
| `the` | `da` |
| `this` | `dis` |
| `that` | `dat` |
| `what` | `wut` |
| `love` | `wuv` |
| `please` | `pwease` |
| `small` | `smol` |
| `little` | `wittwe` |

### Step 3.2: Short All-Caps Acronym Guard (Early Exit)

If `word.isupper()` is true, `len(word) <= 4`, and `word.lower()` is not in `{"true", "null", "for"}`, return `word` unchanged. This keeps acronyms and status codes such as `EOF`, `AST`, and `URL` recognizable while still allowing uppercase keywords like `TRUE`, `NULL`, and `FOR` to transform.

### Step 3.3: Intervocalic Double Liquids (`ll`, `rr`)

Track a per-word boolean `liquid_changed = False`. Match doubled liquids flanked by vowels (including trailing `y` so words like `sorry` match):

```regex
(?i)(?<=[aeiou])(ll|rr)(?=[aeiouy])
```

- Replace each matched letter with `W` if uppercase, otherwise `w`.
- Set `liquid_changed = True` so Steps 3.4 and 3.5 do not stack extra `w` substitutions on the same word.
- Examples: `hello` -> `hewwo`, `sorry` -> `sowwy`, `error` -> `ewwor`, `mirror` -> `miwwor`.

### Step 3.4: Single Rightmost Vowel-Preceded Liquid (`r`, `l`)

Run only when `liquid_changed` is `False`:

```regex
(?i)(?<!^)(?<!w)(?<=[aeiouy])([rl])(?!\1)(?!w)(?![a-z]*(?<=[aeiouy])([rl])(?!\2)(?!w))
```

- `(?<!^)` protects word-initial `r` and `l` (so `rainbow` stays `rainbow`).
- `(?<!w)` and `(?!w)` prevent `r`/`l` adjacent to `w` from turning into double `ww` (so `rawr` stays `rawr`).
- `(?<=[aeiouy])` requires a preceding vowel (so `flow` stays `flow`).
- `(?!\1)` prevents splitting a trailing double liquid such as `ll` in `null`.
- The trailing negative lookahead restricts replacement to the **rightmost** eligible match in the word (so `color` becomes `colow` rather than `cowow`).
- Replace the matched character with `W` if uppercase, otherwise `w`. If the word changed, set `liquid_changed = True`.

### Step 3.5: Onset Consonant-Cluster `r` Fallback (`l`/`r` Count <= 2)

Run only when `liquid_changed` is still `False` and the total count of `r` and `l` characters in `word.lower()` is `<= 2`:

```regex
(?i)(?<=[bcdfghjkmnpqstvz])r(?=[aeiouy])
```

- Replace at most one match (`count = 1`), preserving case (`W` or `w`).
- Only `r` is eligible (not `l`), so `l`-clusters like `flow` stay untouched while `r`-clusters like `struct` -> `stwuct`, `string` -> `stwing`, `print` -> `pwint`, and `true` -> `twue` transform cleanly.
- Excluding `w`, `l`, and `r` from the preceding consonant class avoids `wr`, `rr`, and `lr` pairs.
- Capping at `count = 1` limits multi-cluster words like `program` to `pwogram`.

### Step 3.6: Light `ny` Palatalization

Run regardless of `liquid_changed`:

```regex
(?i)(?<![nkg])n(?=[aou])
```

- Append `Y` if the matched `n` is uppercase, otherwise `y`.
- Restricting the following vowel to `a`, `o`, or `u` transforms `no` -> `nyo` and `null` -> `nyull` while keeping `i`/`e` words like `next` and `index` untouched.
- Blocking preceding `n`, `k`, and `g` prevents awkward clusters.

## 4. Case Preservation Summary

| Context | Rule |
| :--- | :--- |
| Whole-word table | `ALL CAPS` -> `UPPER`, `Title` -> capitalized first letter, else lowercase |
| Liquid replacement (`r`, `l`, `ll`, `rr`) | Per-character: `W` if matched char is uppercase, else `w` |
| `ny` palatalization | `nY` or `NY` matching the case of `n` (`n` + `Y` if uppercase else `y`) |

## 5. Deterministic Every-15th-Token Stutter (`CNAME` & `KEYWORD`)

Maintain two state variables across the token stream: `seen_ident_count = 0` and `pending_stutter = False`.

1. For each `IDENT` (`CNAME` or `KEYWORD`) token, increment `seen_ident_count` by `1` (1-based).
2. When `seen_ident_count % 15 == 0`, set `pending_stutter = True`.
3. Run Steps 2–3 first so the stutter repeats the post-uwufy leading character (for example, `return` -> `retuwn` -> `r-retuwn`).
4. Check stutter eligibility on the transformed token:
   - `len(token) >= 3`
   - `token.isalpha()` is true (skips underscore identifiers like `_tmp` or `write_file`)
   - `"-"` is not already in `token`
5. If eligible while `pending_stutter` is `True`, prepend `f"{lead}-{token}"` where `lead` matches the case of `token[0]` (`r-retuwn`, `R-Retuwn`, `R-RETUWN`), then reset `pending_stutter = False`.
6. If ineligible, leave `pending_stutter = True` so the stutter defers to the next eligible identifier token.

### Compiler Fix-It Hint Normalization

Before comparing an identifier against canonical keywords or symbol names in diagnostics, strip at most one leading stutter prefix using:

```regex
(?i)^([A-Za-z])-(?=\1)
```

## 6. Reference Input / Output Examples

| Input | Output | Primary Rule Applied |
| :--- | :--- | :--- |
| `rawr` | `rawr` | Step 3.4 (`(?<!^)` and `(?<!w)`) |
| `rainbow` | `rainbow` | Step 3.4 (`(?<!^)`) |
| `flow` | `flow` | Step 3.4 & Step 3.5 (`l` after consonant excluded) |
| `color` | `colow` | Step 3.4 (rightmost match only) |
| `hello` | `hewwo` | Step 3.3 (intervocalic `ll`) |
| `sorry` | `sowwy` | Step 3.3 (intervocalic `rr`) |
| `error` | `ewwor` | Step 3.3 sets `liquid_changed = True` |
| `mirror` | `miwwor` | Step 3.3 sets `liquid_changed = True` |
| `return` | `retuwn` | Step 3.4 (rightmost vowel-preceded `r`) |
| `false` | `fawse` | Step 3.4 (rightmost vowel-preceded `l`) |
| `while` | `whiwe` | Step 3.4 (rightmost vowel-preceded `l`) |
| `for` | `fow` | Step 3.4 (rightmost vowel-preceded `r`) |
| `null` | `nyull` | Step 3.4 `(?!\1)` protects `ll`; Step 3.6 adds `ny` |
| `struct` | `stwuct` | Step 3.5 onset `r` fallback (`1` liquid) |
| `string` | `stwing` | Step 3.5 onset `r` fallback (`1` liquid) |
| `print` | `pwint` | Step 3.5 onset `r` fallback (`1` liquid) |
| `true` | `twue` | Step 3.5 onset `r` fallback (`1` liquid) |
| `program` | `pwogram` | Step 3.5 onset `r` fallback with `count = 1` |
| `library` | `librawy` | Step 3.4 (`3` liquids, skips Step 3.5) |
| `no` | `nyo` | Step 3.6 (`n` before `o`) |
| `next` | `next` | Step 3.6 (`e` excluded from `[aou]`) |
| `index` | `index` | Step 3.6 (`n` before consonant `d`) |
| `EOF` | `EOF` | Step 3.2 short all-caps acronym guard |
| `AST` | `AST` | Step 3.2 short all-caps acronym guard |
| `please` | `pwease` | Step 3.1 whole-word table |
| `love` | `wuv` | Step 3.1 whole-word table |

## 7. Language Extras (compiler rules)

### Cat sounds

`CNAME` and `KEYWORD` tokens are counted per file, starting at 1. Every 4th prime
starting from 11 (11, 23, 41, 59, ...) must be followed by one cat sound:
`Nya!`, `Meow`, `Purr` or `Mrrp`, picked as
`SOUNDS[(n * 2654435761 >> 28) % 4]`. A missing, wrong or extra sound is an
error. `rawrx3 nya file` places them; `rawrx3 uwufy` does so automatically.

### `*purrs*`

A method that takes no arguments is called as `(object.method) *purrs*`, never
`object.method()`.

### Stuttering strings

`stutter value ~` evaluates to `value` with its first letter stuttered and a `~`
appended: `h-hello world~`. A value that does not start with an ASCII letter only
gets the `~`. `stutter` is the one keyword exempt from the uwu rule.
