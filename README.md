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
cd cli && freak build              # the fks binary (cli/src/main)
sh tests/common_check.sh path/to/fks   # FREAK common core: same output
```

Script tests are `.fks` files with the expected output in `--> ` comment
lines and an expected curse in a `--! ` line.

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

## License

MIT, see [LICENSE](LICENSE).
