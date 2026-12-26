# VM performance checkpoint (2026-12-27)

Experimental Linux x86-64 results, not a release claim. All seven original .fks/.py pairs are unchanged. Baseline main `5d767413c815e5df08bcacfa70c95df5c4307a66b9235545035e24caadb2143f`; baseline source tree `8901c4e93e65baf9fcf8d6a21e190efd4382bb4d55ac7ab85b83546d2a675b64`; exact tested candidate source tree `13d90d95faade12df9467498dc31ac0bff4d586e28dae6390e1835d284acc82c` (prior to this evidence-only commit).

AMD EPYC 9V45, Debian 13, one pinned logical CPU, FREAK 0.16.1, LLVM IRBuilder/O3/full LTO, Debian Clang + LLD 19.1.7, CPython 3.12.16. 31 shuffled matched blocks per workload, three implementations per block (651 measured process invocations, including startup; stdout byte-checked against Python on every row). Warm filesystem, no benchmark-specific shortcuts. Raw data and executable/fixture SHA-256 identities: [matched-31.json](matched-31.json). MAD is median absolute deviation, not an estimate of all tail conditions.

| Workload | Stock ms | Candidate ms | Python ms | Stock/candidate | Python/candidate | Candidate MAD ms | Candidate max ms | Wins vs stock |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| collections | 78.441 | 49.820 | 37.621 | 1.57× | 0.76× | 3.005 | 68.629 | 31/31 |
| fib | 23.190 | 19.055 | 23.466 | 1.22× | 1.23× | 0.689 | 24.545 | 31/31 |
| loop | 33.232 | 27.644 | 64.439 | 1.20× | 2.33× | 1.040 | 31.640 | 31/31 |
| mandel | 19.053 | 15.917 | 20.000 | 1.20× | 1.26× | 0.335 | 19.726 | 30/31 |
| methods | 16.344 | 14.558 | 20.320 | 1.12× | 1.40× | 0.324 | 16.802 | 31/31 |
| objects | 24.106 | 21.525 | 35.929 | 1.12× | 1.67× | 0.709 | 25.150 | 30/31 |
| sieve | 30.343 | 22.403 | 22.742 | 1.35× | 1.02× | 0.639 | 28.603 | 31/31 |

All seven median improvements; 215/217 wins vs stock, six of seven median wins over CPython. The sieve margin is small, not a general claim of superiority. Collections still trails Python (1.32× slower). Do not combine these results with the older CPython 3.13 README cohort.

## Changes and invariants

- Checked list stores and conditional list reads avoid avoidable fallback work. Boolean/nobody literals are represented by reserved immutable constant slots. Bounds, tag checks, mixed payloads, moving GC and fallback overloads remain. Step budgets still count VM instructions; fusion changes granularity, not whether loops/calls consume steps.
- Ordered maps retain insertion ordering, full byte-based key equality, tombstones and GC behavior. Word checksum uses the existing runtime FNV-1a checksum; table index uses cached full hash in the already allocated index-cell tag and masks power-of-two capacities. Insertion reuses the first empty probe result unless expansion invalidates it. An analytical exact-capacity model estimated 853,749 → 222,359 index slot reads for the 50,000-key benchmark (74% fewer), maximum probe length 173 → 14; counts are not sampled timing instrumentation.
- Immutable VM constants are captured once per invocation of vm_loop. Disassembly of stock FREAK 0.16.1 showed repeated runtime global reads, including ST_RUN; the source values remain centralized. An isolated pure-task constant experiment was stronger but required a much wider mechanical rewrite and was not promoted. This compiler optimization opportunity belongs upstream.
- Empty literal interpolation chunks do not produce work; immediately consumed interpolated map keys remain ordinary FREAK words without entering the VM word pool on successful lookup. All actual expressions execute in order. Unsupported/missing keys use original index handling; general rendering and error semantics are preserved.
- Rejected candidates: raw word metadata, direct word-builder formatting, cached closure-open flag and alternate block-copy/fuser-list changes did not show sufficient independent benefit. No new runtime or compiler ABI.

## Reproduce

Build stock and candidate from their pinned source trees separately using the same official FREAK compiler and Clang/LLD versions:

```sh
cd cli
freak build --O3 --flto -o /path/to/fks
```

Then run the comparison from the evidence commit (or the current PR checkout), which contains the harness. Use the binaries built from the pinned source trees:

```sh
taskset -c 0 python3 tools/bench_compare.py --baseline /path/to/stock/fks --candidate /path/to/candidate/fks --blocks 31 --output matched.json --baseline-revision STOCK_COMMIT --candidate-revision CANDIDATE_COMMIT --toolchain "FREAK 0.16.1 O3 full LTO; Clang+LLD 19.1.7"
```

Both variants must have identical stdout for every Python-paired input. The comparison discovers workloads by matching .fks and .py files. The earlier picture used best-of-three timings on a different runner; not a matched baseline here.

## Remaining bottleneck

Collections continues to spend measurable time constructing and registering new owned map key words on insert. Keep further word-pool layout and integer formatting changes isolated; do not skip exact equality or GC to chase Python.
