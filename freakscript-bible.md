# The FreakScript Bible

## v0.1 "Hello Pilot". The authoritative reference for FreakScript

> FreakScript is to FREAK what JavaScript was supposed to be to Java: the
> same face, a lighter heart. It keeps FREAK's words, its vibe and its error
> voice cast, and drops everything that exists because FREAK compiles to a
> machine with no garbage collector.

If the implementation disagrees with this document, this document wins,
the same rule as `freak-full-bible.md`. Sections marked **🔜** describe the
language's destination, not v0.1; everything else is what v0.1 ships.

---

## 0. What FreakScript is

- A **dynamically typed, garbage-collected scripting language** with FREAK's
  syntax: `pilot`, `task`, `give back`, `say`, `when`, `shape`, `variant`,
  `maybe`, `result`, `?`, `or else`, `|>`, the anime blocks.
- **Embeddable.** The whole implementation is a FREAK package. Any FREAK
  program (Sortie, akuma, a game) can run FreakScript, hand it host tasks,
  and call its tasks back. That is the main reason it exists.
- **Scriptable from the shell.** `fks file.fks`, a REPL, and
  `#!/usr/bin/env fks` scripts. No build step.
- **🔜 In the browser.** The same VM, compiled to wasm32 by FREAK V4.

What it is not: a FREAK compiler, a FREAK subset with a different compiler,
or a transpiler. FREAK and FreakScript are separate languages that share a
**common core** (§12): a program written only in the common core means the
same thing in both.

### 0.1 Status

| Section | v0.1 |
|---|---|
| §1 Files, running, program shape | ✅ |
| §2 Lexical structure | ✅ |
| §3 Values and types | ✅ (`Set`, char literals 🔜) |
| §4 Bindings and scope | ✅ |
| §5 Operators | ✅ |
| §6 Control flow | ✅ |
| §7 Tasks and closures | ✅ (named/default args 🔜) |
| §8 Shapes, variants, doctrines | ✅ (generic shapes are erased; doctrine bounds 🔜) |
| §9 maybe, result, errors | ✅ |
| §10 Anime layer | ✅ subset (see §10) |
| §11 Modules | ✅ std namespaces + `use self::file` (Hangar packages 🔜) |
| §12 FREAK common core | ✅ corpus-tested |
| §13 Standard library | ✅ subset |
| §14 Embedding API | ✅ |
| §15 Gradual typing | ✅ runtime checks; `fks check --strict` 🔜 |
| §16 Async | 🔜 |
| §17 Error voice cast | ✅ |
| §18 Implementation notes | informative |

---

## 1. Files, running, program shape

- Source files are UTF-8 and end in **`.fks`**. A first line that starts with
  `#!` is ignored.
- `fks file.fks [args...]` (or `fks run file.fks`) runs a file, `fks check
  file.fks` only compiles it, `fks -e "code"` runs a snippet, and `fks` with
  no arguments starts the REPL. Install it as `freakscript` too if you like
  the long name.
- **Program shape.** Top-level statements run in source order. Declarations
  (`task`, `shape`, `variant`, `doctrine`, `impl`) are hoisted: a top-level
  statement may call a task declared further down. After the last top-level
  statement, if the file declares `task main()`, it is called. So both FREAK
  program shapes work: a script with root statements, and a program whose
  root holds only declarations plus `main`.
- If `main` takes one parameter, it receives the script arguments as a
  `List<word>`. If `main` returns an `int`, that is the process exit code.
- An uncaught runtime error ("curse", §9.4) stops the script, prints the
  curse with its file, line and a cast line (§17), and exits with code 1.

```
#!/usr/bin/env fks
say "Yo, pilot."
```

---

## 2. Lexical structure

### 2.1 Comments and separators

- `--` starts a line comment. `---` and `--!` are doc comments (comments to
  the runtime).
- Statements are separated by a newline or `;`.
- An expression continues onto the next line when the line ends inside
  `( )`, `[ ]` or `{ }` of an expression, or ends with a binary operator, or
  when the next line starts with `.`, `|>`, `and`, `or` or `or else`.
  A next line that starts with `-`, `(` or `[` begins a new statement.

### 2.2 Keywords

Reserved: `pilot fixed grounded task give back say when if else for each in
repeat times until while break continue shape variant impl doctrine self use
true false yes no hai iie nobody some ok err or and not training arc max
sessions foreshadow payoff deus_ex_machina eventually isekai bringing done
copy move mut lend extern launch`.

Contextual (identifiers elsewhere): `with`, `step`, `as`, `to`.

`yes`/`hai` mean `true`; `no`/`iie` mean `false`.

### 2.3 Literals

- Integers: `42`, `1_000_000`, `0xFF`, `0b1010`, `0o17`. An integer literal is
  an `int`.
- Numbers: `3.14`, `1.0e9`, `2.5e-3`. A literal with `.` or an exponent is a
  `num`.
- Words: `"text"` with escapes `\n \t \r \\ \" \{ \}` and `\u{1F525}`.
  `{expr}` inside a word interpolates any expression (§5.6). Unicode escapes
  must name a scalar value. U+0000 (including `\0` and `\u{0}`) is not
  supported by the current word conversion contract and is a load error.
- Lists `[1, 2, 3]`, maps `{"k": v}`, tuples `(a, b)`, the empty tuple `()`.
  A trailing comma is allowed in all of them.

### 2.4 Names

Identifiers are `[A-Za-z_][A-Za-z0-9_]*`. By convention tasks and bindings
are `snake_case`, shapes, variants and doctrines are `PascalCase`.

---

## 3. Values and types

Every value has one of these types:

| Type | What it is | Notes |
|---|---|---|
| `nobody` | the absence of a value | also the empty `maybe` |
| `bool` | `true` / `false` | |
| `int` | 64-bit signed integer | overflow is a curse, never wraps silently |
| `num` | 64-bit IEEE float | |
| `word` | immutable UTF-8 text | `.length()` counts characters |
| `List<T>` | growable list | reference |
| `Map<K,V>` | hash map, keeps insertion order | reference; keys are `word`, `int`, `bool` |
| tuple `(A, B)` | fixed, immutable sequence | value |
| `maybe<T>` | `some(x)` or `nobody` | |
| `result<T,E>` | `ok(x)` or `err(e)` | |
| shape instance | record with named fields | reference |
| variant value | one case of a variant | reference |
| task | a task or closure | first-class |
| range | `a..b`, `a..=b` | produced by range syntax |

- `List`, `Map`, shape instances and variant values are **references**:
  assigning one to another binding, or passing it to a task, shares it.
  `.copy()` makes a shallow copy.
- Type names (`int`, `List<int>`, `maybe<word>`) appear only in annotations
  (§15). Element type parameters are documentation in v0.1: they are not
  checked.
- `int` and `num` never convert silently except in arithmetic and comparison
  between the two (§5.2). Conversion is explicit: `.to_num()`, `.to_int()`.

### 3.1 Printing

`say v` prints `v` followed by a newline. Words print raw. `int` prints in
decimal. `num` prints with FREAK's formatting (up to 10 significant digits,
`3.0` prints `3`). Lists print `[1, 2, 3]`, maps `{"k": 1}`, tuples `(1, 2)`,
`some(1)`, `ok(1)`, `err("x")`, `nobody`, shapes `Point { x: 1, y: 2 }`,
variants `Contact::Laser` / `Contact::Fort { armor: 3 }`, tasks
`<task name>`. Words nested in containers print quoted.

---

## 4. Bindings and scope

```
pilot x = 1             -- mutable binding
pilot x: int = 1        -- with a checked annotation (§15)
fixed pilot LIMIT = 10  -- cannot be reassigned
grounded pilot y = 2    -- same as fixed pilot
pilot mut z = 3         -- same as pilot
```

- Bindings are block-scoped. A binding may shadow one from an outer block or
  an earlier `pilot` of the same name in the same block.
- Assigning to a `fixed`/`grounded` binding is a compile-time error:
  `This binding was sworn to silence.`
- Assignment: `x = v`, `x += v`, `-=`, `*=`, `/=`, `%=`. Targets may be a
  name, `xs[i]`, `m[k]` or `obj.field`.
- Reading a name nobody declared is a compile-time error for local names and
  a curse for top-level names (which may be defined later at run time).

---

## 5. Operators

### 5.1 Precedence (loosest first)

| Level | Operators | Assoc |
|---|---|---|
| 1 | `\|>` | left |
| 2 | `or else` | right |
| 3 | `or` | left |
| 4 | `and` | left |
| 5 | `not` (prefix) | |
| 6 | `==` `!=` `<` `>` `<=` `>=` | none |
| 7 | `..` `..=` | none |
| 8 | `\|` | left |
| 9 | `^` | left |
| 10 | `&` | left |
| 11 | `<<` `>>` | left |
| 12 | `+` `-` | left |
| 13 | `*` `/` `%` | left |
| 14 | `-` `~` (prefix) | |
| 15 | `**` | right |
| 16 | `?` (postfix), call `f()`, index `a[i]`, field `a.b`, method `a.m()` | left |

### 5.2 Arithmetic

- `int op int` gives `int` for `+ - * % **`; overflow is a curse.
  `/` on two ints truncates toward zero. `%` takes the sign of the dividend.
  Dividing an int by zero is a curse.
- If either side is `num`, both are treated as `num` and the result is `num`
  (IEEE rules, so `1.0 / 0.0` is infinity).
- `int ** int` with a negative exponent is a curse; use nums.
- `+` on two words concatenates. `+` on two lists makes a new list.
  Anything else mixed (`"a" + 1`) is a curse: use interpolation.
- Bitwise `& | ^ ~ << >>` work on ints only. `>>` is arithmetic. A shift
  amount outside `0..=63` is a curse.

### 5.3 Comparison and logic

- `==`/`!=` compare by value: numbers numerically across `int`/`num`, words
  by text, lists/tuples/maps element by element, shapes and variants field by
  field (unless the shape implements `Eq`, §8.4), tasks by identity.
- `< > <= >=` work on numbers and on words (unsigned UTF-8 byte order).
  Anything else is a curse.
- `and`, `or`, `not` take `bool` only and short-circuit. Conditions of `if`,
  `while`, `until`, `training arc` must be `bool`; a non-bool is a curse.
  There is no truthiness.

### 5.4 Pipe

`x |> f(a, b)` means `f(x, a, b)`. `x |> f` means `f(x)`. The right side may
be any call expression, including a method on a namespace (`|> math::abs`).

### 5.5 Ranges

`a..b` (excludes `b`) and `a..=b` (includes `b`) make a range of ints.
`step k` may follow a range only in a `for each` header.

### 5.6 Interpolation

`"{expr}"` evaluates `expr` and inserts it as `say` would print it (words
unquoted). `\{` and `\}` are literal braces.

---

## 6. Control flow

```
if x > 10 { say "big" } else if x > 5 { say "medium" } else { say "small" }

when x {
    1 -> say "one"
    2, 3 -> say "two or three"
    4..=9 -> say "a few"
    _ -> say "many"
}

pilot label = when hp {
    0 -> "down"
    _ if hp < 20 -> "critical"
    _ -> "fine"
}

while cond { }           -- same as repeat while
repeat while cond { }
repeat until done_yet { }
repeat 3 times { }
repeat 3 times with i { say i }   -- i = 0, 1, 2
for each x in [1, 2, 3] { }
for each i in 0..10 step 2 { }
for each (i, x) in xs.enumerate() { }
for each (k, v) in some_map { }  -- insertion order
for each c in "héllo" { }        -- characters
training arc until power >= 9000 max 100 sessions { power += 1000 }
```

- `if` and `when` are expressions when used as a value. A block's value is
  its last expression statement; a block that ends otherwise gives `nobody`.
- `when` arms are `pattern -> body` (`=>` is accepted too). A body is an
  expression or a `{ block }`. Arms are tried in order; the first match wins.
  If nothing matches, `when` used as a statement does nothing, and used as a
  value is a curse: `No route matched. This timeline is a bad end.`
- Patterns: literals (ints, nums, words, bools), `nobody`, ranges `a..b` /
  `a..=b`, `_`, a name (binds the value), several patterns with `,`,
  `some(p)`, `ok(p)`, `err(p)`, tuples `(p, q)`, lists `[p, q]` (exact
  length), `Shape { field, other: p, .. }`, `Variant::Case { field, .. }`,
  `Variant::Case`. A guard `pattern if cond` adds a condition.
- `break` and `continue` work in every loop. `training arc` loops at most
  `max N sessions` times; reaching the cap without the condition becoming
  true is a curse: `The training arc ended and you are still weak.`
- The C-style form `for (pilot i = 0; i < n; i += 1) { }` is accepted.

---

## 7. Tasks and closures

```
task add(a: int, b: int) -> int {
    give back a + b
}
task double(x) => x * 2          -- expression body
task shout(w: word)              -- done-style body
    say w.upper()
done

pilot triple = |x| => x * 3
pilot clamp = |x, lo, hi| {
    if x < lo { give back lo }
    if x > hi { give back hi }
    give back x
}
pilot hello = || say "hi"
```

- Tasks and closures are values. They can be stored, passed and returned.
- A closure captures the bindings it uses **by reference**, like JavaScript:
  if the outer binding changes, the closure sees it, and the closure may
  assign to it. The FREAK capture modes `copy`, `move`, `mut` are accepted;
  `copy` captures a snapshot of each captured binding's value at creation,
  `move` and `mut` mean the default. Top-level bindings are globals, not captures:
  a closure always sees their current value, `copy` or not.
- `give back` without a value, or falling off the end, returns `nobody` (a
  `=>` body returns its expression).
- Calling a task with the wrong number of arguments is a curse.
- Recursion depth is limited (default 10,000 frames); going past it is a
  curse: `Too deep. Even Inception had limits.`
- Nested `task` declarations are local bindings in their block.

---

## 8. Shapes, variants, doctrines

### 8.1 Shapes

```
shape Point { x: num, y: num }
pilot p = Point { x: 3.0, y: 4.0 }
p.x = 5.0

impl Point {
    task length(self) -> num => (self.x * self.x + self.y * self.y).sqrt()
    task origin() -> Point => Point { x: 0.0, y: 0.0 }   -- no self: static
}
say p.length()
say Point::origin()
```

- Fields are separated by commas or newlines. A literal must give every
  field exactly once, in any order; a missing or unknown field is a curse.
  `Point { x, y }` is shorthand for `Point { x: x, y: y }`.
- A task in an `impl` whose first parameter is `self` is a method; others
  are static and are called as `Type::name(...)`.
- Reading or writing an unknown field is a curse.
- Generic shapes `shape Pair<A, B> { first: A, second: B }` are accepted;
  the parameters are not checked.

### 8.2 Variants

```
variant Contact {
    Soldier { id: int, position: num }
    Laser
    Fort { armor: int, hive: word }
}
pilot c = Contact::Soldier { id: 7, position: 1.5 }
when c {
    Contact::Soldier { id, .. } -> say "soldier {id}"
    Contact::Laser -> say "smoke now"
    Contact::Fort { hive, .. } -> say "cosmo on {hive}"
}
```

Payload fields are readable with `.field` too. `impl` works on variants.

### 8.3 Doctrines

```
doctrine Greeter {
    task greet(self) -> word
}
impl Greeter for Point {
    task greet(self) -> word => "I am at {self.x}"
}
```

An `impl D for T` must define every task the doctrine declares, or the
script fails to load: `You swore an oath to Greeter and forgot greet.`
A doctrine may give a default body for a task; types that don't define it
get the default. `value.implements(Greeter)` is true when an impl exists.

### 8.4 Operator doctrines

If a shape implements `Add`, `Sub`, `Mul`, `Div`, `Neg`, `Eq` or `Ord`, the
operators dispatch to its methods `add(self, other)`, `sub`, `mul`, `div`,
`neg(self)`, `equals(self, other) -> bool`, `compare(self, other) -> int`
(negative, zero, positive). `Index` dispatches `a[i]` to `index(self, i)`
and `IndexMut` dispatches `a[i] = v` to `set_index(self, i, v)`.

---

## 9. maybe, result, errors

### 9.1 maybe and result

`some(x)`, `nobody`, `ok(x)`, `err(e)` build values. `when` and `check`
take them apart.

```
check found {
    got x -> say "found {x}"
    nobody -> say "nobody home"
}
check result r {
    ok(v) -> say v
    err(e) -> say "failed: {e}"
}
```

`check v { got x -> ... nobody -> ... }` and `check result v { ... }` are
sugar for the `when` forms with `some(x)` / `ok` / `err` patterns.

### 9.2 `?`

Inside a task, `expr?`:
- on `ok(v)` or `some(v)` gives `v`;
- on `err(e)` returns `err(e)` from the current task;
- on `nobody` returns `nobody` from the current task;
- on any other value is a curse.

At top level, a `?` that would return stops the script like a curse, with
the error as its message.

### 9.3 `or else`

`a or else b` gives the inner value of `some`/`ok`, or the value itself when
it is not `nobody`/`err`; otherwise it evaluates and gives `b`. `b` is only
evaluated when needed.

### 9.4 Curses

A curse is a runtime error: a failed operation that a correct program never
hits (bad types, out-of-range index, overflow, missing field, failed
annotation). A curse unwinds the whole script; there is no `try`/`catch`.
`curse "message"` raises one on purpose. Hosts receive curses as errors
(§14). Expected failures are `result` values, not curses.

`panic "message"` is an alias of `curse` for FREAK code.

---

## 10. Anime layer

| Form | v0.1 behaviour |
|---|---|
| `foreshadow pilot x = v` / `payoff x` | if a foreshadowed binding leaves scope without `payoff`, the script prints a warning to stderr at that point: `Chekhov's gun was never fired: x` |
| `deus_ex_machina "monologue" { }` | runs the block. A monologue under 20 words fails to load: `A miracle needs at least 20 words of setup.` More than 3 miracles in one file warns, more than 10 fails to load |
| `eventually { }` | runs when the enclosing block exits (normally, or by `give back`, `break`, `continue`), last registered first. `eventually if cond { }` checks `cond` at exit. At top level, deferred blocks run on normal script exit (after `main`, if present) or before a module finishes loading. They do not run on a curse. |
| `isekai { } bringing back { a, b }` | runs the block in a fresh scope; only the listed bindings come back out |
| `knowing this will hurt, f()` / `sadly f()` / `for science, f()` | plain calls (prefixes are recorded for `fks audit`, 🔜) |
| annotations `@protagonist`, `@nakige`, ... | accepted and ignored |
| `PLUS ULTRA x` | 🔜 |
| `prob[0.3] chance { }` | runs the block with probability 0.3 |
| `xm3`, `sortie`, `formation`, `causality` | 🔜 (§16) |

---

## 11. Modules

- Std namespaces are always available by qualified name: `math::sqrt(2.0)`,
  `fs::read("a.txt")`. `use std::math` is allowed and changes nothing;
  `use std::math::{sqrt, pi}` binds those names directly.
- `use self::helpers` loads `helpers.fks` from the directory of the current
  file, runs its top level once, and binds the namespace `helpers`.
  `use self::helpers::{greet}` binds `greet`. `use self::sub::thing` loads
  `sub/thing.fks`. Nested modules resolve their own `self::` paths from
  their directory; modules from different directories remain distinct.
  Namespace aliases belong to the importing module (or the main script).
  Every top-level task, shape, variant, doctrine and
  binding of a module is visible to the importer. A load cycle is a curse.
  In v0.1 a module loads when its `use` runs, after the importer was
  compiled, so the importer reaches a module's shapes and variants through
  the module's tasks (`helpers::badge("captain")`), not with literals or
  patterns of its own (🔜 v0.2: modules compile with their importer).
- Hosts decide where modules come from (§14.5). The CLI loads files.
- 🔜 Hangar packages: `use pkg::module` from `hangar.toml` dependencies with
  `kind = "script"`.

---

## 12. The FREAK common core

A FREAK program that uses only the following means the same thing in FREAK
(0.16.x / V4) and in FreakScript:

- `pilot`, `fixed pilot`, `pilot mut`, annotations on bindings and params;
- `task` with `{}` bodies, `give back`, recursion. FreakScript also supports
  `=>` and `done` bodies (§7); FREAK 0.16.1 V3.5 rejects those forms, so
  they are not included in the matched V3.5 common-core corpus. V4
  conformance for these forms is a separate qualification;
- `say`, word interpolation `{name}`, word methods `length` (on ASCII
  text), `upper`, `lower`, `trim`, `contains`, `starts_with`, `ends_with`,
  `replace`;
- `int` and `num` arithmetic within range, comparisons, `and`/`or`/`not`,
  bitwise ops;
- `if`/`else`, `when` with value patterns and `_`, `while`,
  `repeat N times [with i]`, `repeat while/until`, `for each` over ranges and
  lists, `training arc`, `break`, `continue`;
- `List` literals, indexing, `push`, `pop`, `length`; `Map` literals,
  indexing, `has`/`get`;
- `shape` with literals, field access and `impl` methods.

With FREAK V4 the core grows to `maybe`/`result` values (`some`, `nobody`,
`ok`, `err`, `?`, `or else`, `check`): FREAK 0.16 (V3.5) can't return a
`maybe` from a user task yet, so the 0.16 corpus leaves them out.

Differences outside the core, on purpose: lists, maps and shapes are
references in FreakScript and values in FREAK; FreakScript has no borrow
checker, `lend`, lifetimes, pointers, `trust me`, `extern [C]`, sized
integers (`tiny`, `uint`, `float32`, `big`) or compile-time layout.
`word.length()` counts characters in FreakScript and in V4, bytes in V3.5.

The `tests/common/` corpus is built with FREAK and run with `fks`, and the
both executables must exit successfully and their stdout and stderr must
match byte for byte (`tests/common_check.sh path/to/fks`).

---

## 13. Standard library (v0.1)

### 13.1 Always there

`say v`, `say_err v`, `write v` (no newline), `curse msg`, `panic msg`,
`assert(cond, msg)`, `type_of(v) -> word` (`"int"`, `"List"`, `"Point"`, ...),
`len(v)` (same as `.length()`).

### 13.2 Methods

- **int**: `to_num`, `to_word`, `abs`, `min(o)`, `max(o)`, `clamp(lo, hi)`,
  `pow(e)`, `to_char() -> word` (Unicode scalar, curse if out of range,
  a surrogate, or U+0000 which is unsupported).
- **num**: `to_int` (truncates), `to_word`, `round`, `floor`, `ceil`, `abs`,
  `sqrt`, `min`, `max`, `clamp`, `pow`, `to_fixed(digits) -> word`,
  `is_nan`, `is_finite`.
- **word**: `length`, `byte_length`, `upper`, `lower`, `trim`, `trim_start`,
  `trim_end`, `contains`, `starts_with`, `ends_with`, `index_of -> maybe<int>`
  (character index), `replace(a, b)`, `split(sep) -> List<word>`,
  `lines`, `chars`, `slice(a, b)` (characters), `repeat(n)`, `reverse`,
  `to_int -> int` (curse on bad text), `to_num`, `parse_int -> maybe<int>`,
  `parse_num -> maybe<num>`, `byte_at(i) -> int`, `char_at(i) -> word`,
  `code_at(i) -> int` (Unicode scalar at zero-based character index, not
  byte offset; curses on out-of-range indices or malformed UTF-8), `is_empty`.
- **List**: `length`, `is_empty`, `push`, `pop -> maybe`, `insert(i, v)`,
  `remove_at(i) -> value`, `get(i) -> maybe`, `first`, `last` (maybe),
  `contains`, `index_of -> maybe<int>`, `map(f)`, `filter(f)`,
  `reduce(init, f)`, `each(f)`, `any(f)`, `all(f)`, `find(f) -> maybe`,
  `sort()` (ints, nums or words), `sort_by(f)` (key task), `reverse()`
  (in place), `reversed()` (copy), `join(sep)`, `slice(a, b)`,
  `concat(other)`, `copy`, `enumerate -> List<(int, T)>`, `sum`, `min`,
  `max` (maybe), `clear`.
- **Map**: `length`, `is_empty`, `has(k)`, `get(k) -> maybe`, `set(k, v)`,
  `remove(k) -> maybe`, `keys`, `values`, `entries -> List<(K, V)>`, `copy`,
  `clear`. `m[k]` on a missing key is a curse; `m[k] = v` inserts.
- **maybe/result**: `is_some`, `is_nobody`, `is_ok`, `is_err`,
  `unwrap()` (curse on nobody/err), `unwrap_or(d)`, `map(f)`.
- **tuple**: `length`, `t[i]`, `t.0`, `t.1`.
- **task**: `name -> word`, `arity -> int`.

### 13.3 Namespaces

- `math::` `pi`, `e`, `sqrt`, `pow`, `abs`, `min`, `max`, `floor`, `ceil`,
  `round`, `sin`, `cos`, `tan`, `atan2`, `log`, `exp`, `random() -> num`
  (0 to 1), `random_int(lo, hi)` (inclusive), `seed(n)`.
- `time::` `now_ms() -> int`, `sleep_ms(n)`, `monotonic_ns() -> int`,
  `monotonic_ms() -> int` (elapsed-time clocks, distinct from wall-clock
  `now_ms()`; time capability required).
- `json::` `parse(w) -> result<value, word>`, `stringify(v) -> word`
  (`pretty(v)` with indentation). Objects become maps. Because words cannot
  preserve U+0000 through the current byte-buffer conversion, any JSON string
  or key containing it produces `err` (never an empty word). Invalid Unicode
  escapes, unpaired surrogates and unescaped control characters also produce
  `err`.
- `fs::` (host capability `fs`) `read(path) -> result<word, word>`,
  `write(path, w) -> result<void, word>`, `append`, `exists -> bool`,
  `list(dir) -> result<List<word>, word>`, `delete`.
- `process::` (host capability `process`) `args() -> List<word>`,
  `env(name) -> maybe<word>`, `exit(code)`,
  `run(cmd) -> result<word, word>` runs one shell command, returning its
  NUL-free UTF-8 stdout on exit code zero; nonzero exit, spawn failure,
  invalid output or capture overflow returns `err` (with exit code and
  valid stderr diagnostics when available). Captures are bounded to 16 MiB
  per stream; no automatic deadline. On Unix this uses /bin/sh -c;
  on Windows the COMSPEC shell is invoked using the command-ticket
  argument convention (complex cmd.exe quoting still needs native
  Windows conformance).

The CLI host grants every capability. Embedded hosts grant none unless they
say so; calling a namespace without its capability is a curse:
`This door is sealed. The host did not grant fs.`

---

## 14. Embedding API

FreakScript ships as the Hangar package `freakscript`. A FREAK host drives it
through plain tasks (FREAK 0.16 has no task values, so host calls come back
to the host as a status, not a callback):

```
use freakscript::{fks_reset, fks_load, fks_run, fks_status, fks_host_name,
    fks_arg_count, fks_arg_word, fks_return_word, fks_error}

fks_reset()
fks_grant("fs")
fks_host_task("ide", "open_file", 1)        -- script may call ide::open_file(path)
fks_load("plugin.fks", source)
pilot mut st = fks_run()
repeat while st == FKS_HOST {
    when fks_host_name() {
        "ide::open_file" -> { open_file(fks_arg_word(0)); fks_return_bool(true) }
        _ -> fks_return_nobody()
    }
    st = fks_resume()
}
if st == FKS_CURSED { say_err fks_error() }
```

### 14.1 Lifecycle

| Task | Does |
|---|---|
| `fks_reset()` | drops every script, value and binding; a fresh VM |
| `fks_set_budget(steps, memory_cells, depth)` | limits per run; 0 = no limit. Hitting one is a curse. A step is one VM instruction; every loop round and every call costs at least one, but how many a line takes may change between releases |
| `fks_grant(capability)` | `"fs"`, `"process"`, `"time"`, `"random"` |
| `fks_load(name, source) -> bool` | compiles a script; false + `fks_error()` on a load error |
| `fks_run() -> int` | runs the loaded script's top level (and `main`) |
| `fks_call(task_name, argc) -> int` | calls a script task with the `argc` values pushed by `fks_push_*` |
| `fks_resume() -> int` | continues after a host call |
| `fks_status() -> int` | last status |

Statuses: `FKS_DONE` (0), `FKS_HOST` (1, a host task was called),
`FKS_CURSED` (2), `FKS_LOAD_ERROR` (3).

### 14.2 Values across the boundary

- Push arguments for `fks_call`: `fks_push_int`, `fks_push_num`,
  `fks_push_word`, `fks_push_bool`, `fks_push_nobody`, `fks_push_json(w)`.
- Host-call arguments: `fks_arg_count()`, `fks_arg_type(i) -> word`,
  `fks_arg_int(i)`, `fks_arg_num(i)`, `fks_arg_word(i)`, `fks_arg_bool(i)`,
  `fks_arg_json(i) -> word` (any value as JSON).
- Answers to a host call: `fks_return_int`, `_num`, `_word`, `_bool`,
  `_nobody`, `_json(w)`, `_ok_word(w)`, `_err_word(w)`.
- After `FKS_DONE` from `fks_call`: `fks_result_type()`, `fks_result_int()`,
  `fks_result_num()`, `fks_result_word()`, `fks_result_bool()`,
  `fks_result_json()`.
- Globals: `fks_global_json(name) -> word`, `fks_set_global_json(name, w)`.

### 14.3 Output

By default `say` writes to the host's stdout. `fks_capture_output(true)`
collects it instead: `fks_output() -> word`, `fks_clear_output()`.

### 14.4 Errors

`fks_error()` is the curse or load error text, `fks_error_line()` its line,
`fks_error_file()` its script name. `fks_error_source_line()` returns the
corresponding line from the exact source supplied at compilation (or an empty
word if unavailable), including module compile errors and runtime curses.
It never reads the filesystem again.

### 14.5 Snapshots (🔜 v0.2)

While the VM is stopped at a host call, `fks_snapshot() -> word` serializes
its whole state (stack, frames, globals, heap, open host call) and
`fks_restore(w) -> bool` brings it back. A VM state never holds hidden native
state across a pause, so a snapshot taken at any host call is complete. This
is what a visual novel engine needs for save-anywhere and rollback: every
line of dialogue and every choice is a host call, so every one is a save
point. v0.1 keeps that invariant; the two tasks land in v0.2.

### 14.6 Modules from the host

Set `fks_set_module_root(dir)` before `fks_load` to choose the main script's
module base directory (the CLI sets it to the script directory). Nested
module identities are logical root-and-path pairs; the loader does not
coalesce filesystem aliases such as symlinks. When a script runs
`use self::x`, a host that called
`fks_host_modules(true)` gets `FKS_HOST` with `fks_host_name()` =
`"use::x"`; a nested import from `sub/a` of `self::b` requests
`"use::sub/b"`. The callback answers with `fks_return_word(source)` or
`fks_return_nobody()` (not found). Without it, the CLI loader reads files.

---

## 15. Gradual typing

- Annotations are optional: `pilot x: int = 1`, `task f(a: word) -> bool`.
- When present they are **checked at run time** at the boundary: binding
  initialisation and assignment, parameters on entry, results on
  `give back`. A mismatch is a curse:
  `Expected int, got word. That's not who you are.`
- Checked names: `int`, `num`, `word`, `bool`, `List`, `Map`, `maybe`,
  `result`, tuple `( )`, shape and variant names, `void` (only `nobody`),
  `any` (anything). `num` accepts an `int` and converts it. Generic
  arguments (`List<int>`) are not checked in v0.1.
- 🔜 `fks check --strict` will check annotations statically and
  require them on every task signature.

---

## 16. 🔜 Async

`async task`, `await`, a host event loop, timers and `sortie`/`formation`
squadrons on top of it (hyakki vocabulary), so browser and IDE hosts can
await I/O. Not in v0.1.

---

## 17. Error voice cast

Load errors and curses print as:

```
cursed: index 7 is out of range for a list of 3
 --> squad.fks:12
   |
12 | say squad[7]
   |
"I mustn't run away. I mustn't run away."
```

The last line is a random cast line from the FREAK voice cast (§14 of the
FREAK bible). `FREAKSCRIPT_PLAIN=1` drops the cast line and colours.

---

## 18. Implementation notes (informative)

- One FREAK package: `lex.fk` (tokens), `core.fk` (single-pass Pratt
  compiler to bytecode with resolved locals and Lua-style upvalues, the
  "shikigami" VM, std, embedding), `prelude.fks` (callback methods).
- The compiler first emits plain stack bytecode. A second pass fuses it, one
  task at a time, into packed instructions: one int with an opcode, two
  operands and a destination. An operand names the stack top, a global, a
  constant, a small int or a local, so `n - 1` or `i < 10` runs without
  pushing anything. An instruction whose fast path doesn't fit (a doctrine
  operator, an overflow, a wrong type) pushes its operands and runs the
  plain one, so there is one definition of what an operator means.
- Field reads and writes, method calls and shape literals remember the type
  they saw last next to the instruction.
- Values are 16-byte cells: a tag and a payload (an int, or a num's bits).
  Globals and constants sit below the value stack in the same block, which
  is why a script holds at most 16382 top-level names. Lists, maps, shapes,
  closures and boxes live in an object table whose slots point into a
  shared element arena. These blocks are raw memory (`std::ffi`); words live
  in a string pool.
- Host calls stop the VM loop and return `FKS_HOST`; the explicit VM stack
  makes resuming trivial. The same property gives budgets and, later, async.
- Garbage collection: mark-sweep with arena compaction, run between host
  calls and when allocation crosses a threshold. Roots: the value stack,
  globals, open upvalues, host-pinned values.
