# rawrx3 Kawaii UwU Sugoi Preprocessor Ruleset

This specification defines the deterministic, readability-first transformation pipeline for converting source code identifiers and keywords (`CNAME` and `KEYWORD` tokens) into `rawrx3` kawaii uwu sugoi style. Every step produces identical output for identical input without randomness.

## 1. Tokenization & Non-Identifier Guards

Scan the input stream into four token kinds before applying any rewrite:

| Token Kind | Pattern | Action |
| :--- | :--- | :--- |
| `COMMENT` | `//[^\n]*` or `/\*[\s\S]*?\*/` | Emit unchanged |
| `STRING` | Double- or single-quoted literal with backslash escapes | Emit unchanged |
| `IDENT` | `[A-Za-z_][A-Za-z0-9_]*` (covers both `CNAME` and `KEYWORD`) | Run Steps 2–5 |
| `OTHER` | Symbolic operators (`+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`), punctuation, numbers, whitespace | Emit unchanged |

If integrating directly with a lexer that already emits typed tokens, run Steps 2–5 only on `CNAME` and `KEYWORD` tokens and emit every other token untouched.

## 2. Identifier Splitting (`snake_case`, `camelCase`, & `PascalCase`)

Split each `IDENT` token into word pieces before rewriting, then rejoin with the original separators so word boundaries remain clear:

1. Split on `_`, keeping empty segments (such as leading or trailing underscores) in place.
2. For each non-empty segment, match sub-tokens with `[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[0-9]+`.
3. If joining the matched sub-tokens reproduces the segment verbatim, transform each alphabetic sub-token independently in Step 3. Otherwise, pass the whole segment to Step 3.
4. Rejoin sub-tokens directly and rejoin underscore segments with `_`.

## 3. Per-Word Rewrite Pipeline

Run the following guards and rules in strict order on each alphabetic sub-token `word`, tracking a per-word boolean `mutated = False`. Non-alphabetic pieces (such as digits) are returned unchanged.

`TitleCase` and `PascalCase` words follow the exact same rules as `lowercase` words so every casing behaves uniformly.

### Step 3.1: High-Signal Whole-Word Dictionary (Early Exit)

Check `word.lower()` against the fixed high-recognition lookup table. When matched, mirror the source casing (`ALL CAPS`, `Title Case`, or `lowercase`) and return immediately:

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

### Step 3.2: Word-Shape Guards (Early Exit)

1. **Acronym shield:** If `word.isupper()` is true and `len(word) <= 4`, return `word` unchanged (protects `EOF`, `AST`, `URL`, `RNG`, `HTTP`, `JSON`, etc.).
2. **Short-word floor:** If `len(word) <= 2` (and `word` was not matched in Step 3.1), return `word` unchanged so short tokens (`if`, `in`, `as`, `is`, `or`, `id`, `ok`) stay scannable.

### Step 3.3: Intervocalic Double Liquids (`ll`, `rr`)

Match doubled liquids flanked by vowels (including trailing `y` so words like `sorry` match):

```regex
(?i)(?<=[aeiou])(ll|rr)(?=[aeiouy])
```

- Replace each matched letter with `W` if uppercase, otherwise `w`.
- If at least one match was replaced, set `mutated = True`.
- Examples: `hello` -> `hewwo`, `sorry` -> `sowwy`, `error` -> `ewwor`, `mirror` -> `miwwor`.

### Step 3.4: Dynamic-Budget Liquid Rewrite (`r`, `l`)

Run only when `mutated` is `False`. Scan eligible indices right-to-left using:

- **Length-scaled edit budget:** `max_edits = 1 if len(word) < 7 else 2`.
- **Dynamic minimum gap:** `4` when `len(word) <= 5`, `3` when `6 <= len(word) <= 8`, and `2` when `len(word) >= 9`.
- **Consecutive `[rl][vowel]` gap override:** When two adjacent candidates sit at distance `2` (`abs(i - edited[-1]) == 2`) and both are valid `[rl][vowel]` onsets (such as `ra` + `ry` in `library` -> `libwawy` and `temporary` -> `tempowawy`), bypass `min_gap` while still respecting `max_edits`.
- **Eligibility guards:**
  - Protect index `0` (`rainbow` stays `rainbow`) and word-final `r` (`parameter` -> `pawameter`, `character` -> `chawacter`, `number` -> `number`, `header` -> `header`).
  - Block candidates adjacent to `w`, `l`, or `r` (`rawr`, `world`, `early`, `curl`).
  - Block coda `l` (`nxt not in "aeiouy"`) whenever `"r"` appears anywhere in `word.lower()` (`result` stays `result`, while `false` -> `fawse` and `else` -> `ewse`).
  - Block both positions inside `[l][vowel][r][vowel][vowel]` spans (`calorie` stays `calorie`).
  - Allow onset `r` before a vowel after the 11 onset obstruents `[bcdfgkpstvz]` or digraph tails `th`, `sh`, and `ph`, including 4-letter words unless listed in `AMBIGUOUS_4_CL` (`drop` -> `dwop`, `from` -> `fwom`, `true` -> `twue`, while `grow` and `glow` stay unchanged).

```python
VOWELS = "aeiouy"
ONSET_CONS = set("bcdfgkpstvz")
DIGRAPH_TAILS = {"th", "sh", "ph"}
AMBIGUOUS_4_CL = {
    "grow", "brew", "crow", "draw", "flea", "free",
    "glow", "pray", "prod", "slow", "tray",
}

def dynamic_min_gap(word_len: int) -> int:
    if word_len <= 5:
        return 4
    if word_len <= 8:
        return 3
    return 2

def is_liquid_vowel_onset(low: str, i: int) -> bool:
    if i <= 0 or i + 1 >= len(low):
        return False
    ch = low[i]
    nxt = low[i + 1]
    if ch not in ("r", "l") or nxt not in VOWELS:
        return False
    prev = low[i - 1]
    if prev == "w" or nxt in ("w", "l", "r"):
        return False
    return (
        prev in VOWELS
        or prev in ONSET_CONS
        or (i >= 2 and low[i - 2 : i] in DIGRAPH_TAILS)
    )

def in_l_v_r_vv(low: str, i: int) -> bool:
    if i + 4 < len(low):
        if (
            low[i] == "l"
            and low[i + 1] in VOWELS
            and low[i + 2] == "r"
            and low[i + 3] in VOWELS
            and low[i + 4] in VOWELS
        ):
            return True
    if i >= 2 and i + 2 < len(low):
        if (
            low[i - 2] == "l"
            and low[i - 1] in VOWELS
            and low[i] == "r"
            and low[i + 1] in VOWELS
            and low[i + 2] in VOWELS
        ):
            return True
    return False

def is_eligible_r_or_l(word: str, i: int) -> bool:
    low = word.lower()
    ch = low[i]
    if i == 0 or ch not in ("r", "l"):
        return False
    if i == len(low) - 1 and ch == "r":
        return False
    prev = low[i - 1]
    nxt = low[i + 1] if i + 1 < len(low) else ""
    if prev in ("w", "l", "r") or nxt in ("w", "l", "r"):
        return False
    if ch == "l" and nxt not in VOWELS and "r" in low:
        return False
    if in_l_v_r_vv(low, i):
        return False
    if prev in VOWELS:
        return True
    if ch == "r" and nxt in VOWELS:
        if len(word) >= 5 or (len(word) == 4 and low not in AMBIGUOUS_4_CL):
            if prev in ONSET_CONS:
                return True
            if i >= 2 and low[i - 2 : i] in DIGRAPH_TAILS:
                return True
    return False

def uwufy_liquids(word: str) -> tuple[str, bool]:
    low = word.lower()
    max_edits = 1 if len(word) < 7 else 2
    min_gap = dynamic_min_gap(len(word))
    chars = list(word)
    edited: list[int] = []

    candidates = [i for i in range(len(word)) if is_eligible_r_or_l(word, i)]
    for i in reversed(candidates):
        if len(edited) >= max_edits:
            break
        overrides_gap = (
            bool(edited)
            and abs(i - edited[-1]) == 2
            and is_liquid_vowel_onset(low, i)
            and is_liquid_vowel_onset(low, edited[-1])
        )
        if not overrides_gap and any(abs(i - prev) < min_gap for prev in edited):
            continue
        chars[i] = "W" if chars[i].isupper() else "w"
        edited.append(i)

    return "".join(chars), bool(edited)
```

### Step 3.5: Single `ny` Palatalization

Run only when `mutated` is `False`:

```regex
(?i)(?<![nkg])(n)(?=[aou])
```

- Replace at most one match (`count = 1`) with `NY` if the matched `n` is uppercase, otherwise `ny`. If replaced, set `mutated = True`.
- Restricting the following vowel to `a`, `o`, or `u` transforms `no` -> `nyo`, `null` -> `nyull`, and `none` -> `nyone` (`None` -> `NYone`) while keeping `next` and `index` untouched.

## 4. Case Preservation Summary

| Context | Rule |
| :--- | :--- |
| Whole-word table | `ALL CAPS` -> `UPPER`, `Title` -> capitalized first letter, else lowercase |
| Liquid replacement (`r`, `l`, `ll`, `rr`) | Per-character: `W` if matched char is uppercase, else `w` |
| `ny` palatalization | `NY` if matched `n` is uppercase, else `ny` |

## 5. Deterministic Every-15th-Token Stutter (`CNAME` & `KEYWORD`)

Maintain two state variables across the token stream: `seen_ident_count = 0` and `pending_stutter = False`.

1. For each `IDENT` (`CNAME` or `KEYWORD`) token, increment `seen_ident_count` by `1` (1-based).
2. When `seen_ident_count % 15 == 0`, set `pending_stutter = True`.
3. Run Steps 2–3 first so the stutter repeats the post-uwufy leading character (`return` -> `retuwn` -> `r-retuwn`).
4. Check stutter eligibility on the transformed token: `len(token) >= 3`, `token.isalpha()` is true, and `"-"` is not already in `token`.
5. If eligible while `pending_stutter` is `True`, prepend `f"{lead}-{token}"` matching the case of `token` (`r-retuwn`, `S-Stwuct`, `P-PWEASE`), then reset `pending_stutter = False`.
6. If ineligible, leave `pending_stutter = True` so the stutter defers to the next eligible identifier token.

### Compiler Fix-It Hint Normalization

Before comparing an identifier against canonical keywords or symbol names in diagnostics, strip at most one leading stutter prefix using:

```regex
(?i)^([A-Za-z])-(?=\1)
```

## 6. Reference Input / Output Examples

| Input | Output | Primary Rule Applied |
| :--- | :--- | :--- |
| `+`, `-`, `*`, `/`, `%` | `+`, `-`, `*`, `/`, `%` | Section 1 (`OTHER` symbolic operators) |
| `drop` | `dwop` | Step 3.4 (4-letter onset `r`, not in `AMBIGUOUS_4_CL`) |
| `from` | `fwom` | Step 3.4 (4-letter onset `r`, not in `AMBIGUOUS_4_CL`) |
| `true` | `twue` | Step 3.4 (4-letter onset `r`, not in `AMBIGUOUS_4_CL`) |
| `grow` / `glow` | `grow` / `glow` | Step 3.4 (`AMBIGUOUS_4_CL` twin guard) |
| `print` / `struct` / `thread` | `pwint` / `stwuct` / `thwead` | Step 3.4 (onset obstruents + `th`/`sh`/`ph`) |
| `program` | `pwogwam` | Step 3.4 (`len=7`, `max_edits=2`, `min_gap=3`) |
| `library` / `Library` | `libwawy` / `Libwawy` | Step 3.4 (`[rl][vowel]` consecutive-onset gap override) |
| `temporary` | `tempowawy` | Step 3.4 (`len=9`, `max_edits=2`, `min_gap=2`, `[rl]V` override) |
| `calorie` | `calorie` | Step 3.4 (`in_l_v_r_vv` span guard) |
| `parameter` | `pawameter` | Step 3.4 (word-final `r` protected) |
| `character` | `chawacter` | Step 3.4 (word-final `r` protected) |
| `number` / `header` | `number` / `header` | Step 3.4 (word-final `r` protected) |
| `result` | `result` | Step 3.4 (coda `l` blocked when `r` is in word) |
| `world` / `early` / `curl` | `world` / `early` / `curl` | Step 3.4 (adjacent `w`/`l`/`r` guard) |
| `false` / `else` | `fawse` / `ewse` | Step 3.4 (coda `l` without `r` in word) |
| `hello` / `sorry` / `error` | `hewwo` / `sowwy` / `ewwor` | Step 3.3 (intervocalic `ll`/`rr`) |
| `no` / `null` / `none` / `None` | `nyo` / `nyull` / `nyone` / `NYone` | Step 3.5 (`ny` / `NY` palatalization) |
| `EOF`, `AST`, `RNG`, `HTTP`, `JSON` | `EOF`, `AST`, `RNG`, `HTTP`, `JSON` | Step 3.2 (acronym shield, `isupper()` and `len <= 4`) |
| `please` / `Please` / `love` | `pwease` / `Pwease` / `wuv` | Step 3.1 (whole-word dictionary) |

## 7. Notes for this implementation

- The liquid guards use the short-word floor of Step 3.2; `ny` still applies to
  two-letter words, as the `no` -> `nyo` example requires.
- Step 3.5 turns `number` into `nyumber`. The table in section 6 says it stays.
- Before a `~` on the same line, a stutter is deferred, because `x-x...~` is a
  stutter string.
