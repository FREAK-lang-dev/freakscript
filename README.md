# FreakScript

FREAK's lighter, garbage-collected scripting sibling: FREAK's syntax
(`pilot`, `task`, `give back`, `when`, `shape`, `variant`, `maybe`,
`result`, `?`, `|>`, the anime blocks) with dynamic types, a GC, and an
explicit-stack VM that any FREAK program can embed.

```
shape Eishi { name: word, power: int }

task rank(e) => when e.power {
    9000..=99999 -> "ace"
    5000..9000 -> "veteran"
    _ -> "rookie"
}

pilot squad = [Eishi { name: "Takeru", power: 9500 }, Eishi { name: "Meiya", power: 7000 }]
for each e in squad { say "{e.name}: {rank(e)}" }
say squad.map(|e| e.power).sum()
```

- **The spec** is [`freakscript-bible.md`](freakscript-bible.md).
- **The package** (`src/`): `lex.fk` (tokens), `core.fk` (single-pass
  compiler to bytecode, the "shikigami" stack VM, GC, std, embedding API),
  `prelude.fks` (callback methods written in FreakScript itself).
- **The CLI** (`cli/`): `fks file.fks`, `#!/usr/bin/env fks`, `fks check`,
  `fks -e`, and a REPL.

## Build and test

Needs FREAK 0.16.1.

```
freak test                         # tests/scripts/*.fks + the embedding API
cd cli && freak build --O3 --flto  # the fks binary (cli/src/main)
sh tests/common_check.sh path/to/fks   # FREAK common core: same output
```

`--O3 --flto` makes scripts run 30 to 40% faster than a plain `freak build`;
use it for a program that embeds FreakScript too.

Script tests are `.fks` files with the expected output in `--> ` comment
lines and an expected curse in a `--! ` line.

When you change the compiler or the VM, compare it with a build from before
the change: `tests/fuzz.py old_fks new_fks 5000` runs random scripts under
both and reports any difference in output, error or exit code.

## Speed

`bench/run.sh path/to/fks` times the scripts in `bench/` against the same
programs in Python. Best of three, process start included, on a 4-core
Linux x64 cloud machine with CPython 3.13:

| bench | v0.1.0 | earlier optimized snapshot | CPython |
|---|---|---|---|
| fib (calls) | 143 ms | 28 ms | 30 ms |
| loop (int arithmetic) | 244 ms | 36 ms | 78 ms |
| mandel (num arithmetic) | 149 ms | 23 ms | 26 ms |
| methods | 76 ms | 21 ms | 29 ms |
| objects (shapes) | 118 ms | 42 ms | 44 ms |
| sieve (list indexing) | 199 ms | 42 ms | 34 ms |
| collections (word-keyed maps) | 263 ms | 127 ms | 56 ms |

Newer matched VM qualification (separate hardware/Python cohort; 31 blocks,
all output bytes checked): [VM performance checkpoint](bench/vm-qualification/README.md).
All seven medians improved against pinned stock main, with six median wins
against CPython 3.12.16. Collections is still slower than Python.

A subsequent four-way, same-runner cohort is in [bold VM qualification](bench/vm-bold-qualification/README.md): all seven median wins over CPython 3.12.16; remaining regressions and distinct baselines documented.

The [bulk VM checkpoint](bench/vm-bulk-qualification/README.md) records the further matched gains in list and map workloads: all seven ordinary-path medians beat CPython 3.12.16 in that cohort.

## Embedding

```
use freakscript::{fks_reset, fks_host_task, fks_load, fks_run, fks_resume,
    fks_host_name, fks_arg_word, fks_return_bool, fks_error}

fks_reset()
fks_host_task("ide", "confirm", 1)       -- the script may call ide::confirm(text)
fks_load("plugin.fks", source)
pilot mut st = fks_run()
repeat while st == 1 {                   -- 1 = a host call is waiting
    fks_return_bool(ask_user(fks_arg_word(0)))
    st = fks_resume()
}
if st == 2 { say_err(fks_error()) }      -- 2 = cursed
```

Host calls stop the VM and come back to the host as a status, so a host
can answer them whenever it likes; the VM never holds native state across
a pause. That is what makes save-anywhere snapshots (bible §14.5, v0.2) and
the planned visual novel engine possible.

Statuses: 0 done, 1 host call, 2 cursed, 3 load error. Capabilities
(`fs`, `process`, `time`) are off until the host calls `fks_grant`.

## Experimental game development

See [the indexed-framebuffer game host](examples/GAMES.md): a native Windows
window adapter, portable headless frame runner, held/edge keyboard and pointer input, monotonic
timing, packed pixel buffers, native sprite blitting, optional indexed PNG sheet packer, a four-voice FREAK mixer with optional WinMM output,
and small Christmas and audio demos. The host is opt-in; ordinary FreakScript
scripts are unchanged. Real Windows device and latency qualification is pending.

## License

MIT, see [LICENSE](LICENSE).
