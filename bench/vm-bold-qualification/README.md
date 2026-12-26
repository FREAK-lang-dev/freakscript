# Bold VM qualification checkpoint (2026-12-27)

Experimental Linux x86-64 results, not release claims. Four variants were measured in the **same** randomized cohort, with unchanged repository benchmark fixtures and output validation. The original-main reference predates #14; baseline is exact #14 code (`ccf81ecb2601bb1bd381e716140dcce495e937d571250aa7273668365a215835`); candidate is the composed implementation before the budget-test and evidence-only commits. The later #14 doc fix changes no compiler input. Tested code tree: `a17bb79c8620bcf33fb45a47ebb4d651c9fc48dd46600b13549a933eb97a804a`, candidate `src/core.fk` SHA-256 `c2d9fa5afdb76d9f4a0bfc44f277eb6d6df4f35c450f61f051f6df4b6844d7ac`.

AMD EPYC 9V45, Debian 13, one pinned logical CPU, FREAK 0.16.1 IRBuilder/O3/full LTO, Debian Clang + LLD 19.1.7, CPython 3.12.16. 31 shuffled blocks per workload, four variants per block, 868 process-start-inclusive measurements. Every stdout byte checked against the corresponding Python result. Warm filesystem; no changed benchmark input. [Raw samples, fixture hashes and statistics](matched-31.json). MAD is median absolute deviation.

| Workload | Original main ms | #14 ms | Bold ms | Python ms | Python/bold | Original/bold | Bold MAD ms | Bold max ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| collections | 86.328 | 52.981 | 35.245 | 40.928 | 1.16× | 2.45× | 1.366 | 41.699 |
| fib | 22.163 | 19.667 | 19.516 | 24.823 | 1.27× | 1.14× | 1.110 | 27.633 |
| loop | 33.541 | 27.982 | 3.192 | 65.529 | 20.53× | 10.51× | 0.199 | 7.247 |
| mandel | 20.222 | 16.899 | 15.249 | 20.734 | 1.36× | 1.33× | 0.632 | 18.185 |
| methods | 17.546 | 15.544 | 15.449 | 21.851 | 1.41× | 1.14× | 0.547 | 18.705 |
| objects | 26.449 | 24.057 | 24.613 | 39.107 | 1.59× | 1.07× | 1.607 | 69.311 |
| sieve | 30.402 | 22.592 | 15.957 | 22.486 | 1.41× | 1.91× | 0.603 | 32.951 |

All seven candidate medians beat Python in this cohort. The integer-reduction workload is 20.53× faster than Python and 10.51× faster than original main. Collections wins against Python for the first time in these matched cohorts. Objects is 2.3% slower than the immediate #14 baseline, though faster than original main and Python. Fib and methods are essentially flat versus #14. No multiplying unrelated speedups. No claim of broad language-wide or release performance superiority.

## Isolated treatments

- **Inline words:** immutable NUL-free words of up to 15 bytes in a checked 32-byte record; long or NUL-bearing words retain FREAK-owned storage. Exact byte equality after hash collisions, insertion ordering, and GC are preserved. Short interpolated map keys can be produced and looked up without host-word allocation. The existing pending-host-argument rooting/reset gap is closed so raw records cannot become stale under GC. Report-only malloc interposition on the unchanged collections fixture measured 504,908 → 5,281 allocation calls in the isolated candidate (98.95% removed); cumulative requested bytes 112.6 → 102.7 MB, not RSS. 21 matched isolated rows per variant: #14 55.448 ms, candidate 36.466 ms, Python 39.872 ms. Not combined with the final cohort.
- **Strided list fill:** producer qualifies exact bytecode loop shape and independent invariant operands. Runtime guards list bounds, tags, stride and overflow, and borrows no pointer across allocations or GC. Any guard failure follows original instructions. 12-block isolated sieve 22.421 → 15.321 ms, Python 22.542 ms; no changes to input. 39 exact budget interruption states matched.
- **Scalar reduction:** marks only true backedge opcodes before fixup overwrites numeric targets, then verifies complete loop shape (integer comparison, direct accumulator, expression, update, positive stride, distinct/invariant slots). Executes each iteration using checked integer arithmetic; no closed-form replacement. On side exit commits only completed iterations and resumes original condition/body. Active budgets retain exact original dispatch. 165 generated exact CLI differential controls; 79 independently compared embedding step-budget snapshots, including overflow partial state.
- **Bounded finite multiply groups:** two multiply instructions plus add/subtract; no reassociation. Producer proves original instruction boundaries and excludes branch leaders. IEEE binary64 exponent admission proves finite intermediate results; all mixed/int/nonfinite/large values use unchanged original instructions. The unbounded experiment changed observable NaN sign on 14 of 480 cases and was rejected; bounded guard restores exact output for all 480 differential operations. Numeric control uses portable NaN comparisons rather than platform-specific display in hosted tests.

Rejected broad scalar and call-region interpreters, direct call grouping, and shape allocation/copy experiments: no consistent improvement. The unbounded numeric group is not promoted. All shortcuts are generic bytecode/representation rules, not benchmark-name or input-specific recognition.

## Reproduction

Build both prior source checkpoints and the candidate implementation separately, using the exact same compiler and linker. From each checkout:

```sh
cd cli
freak build --O3 --flto -o /path/to/fks
```

Run the comparison from the evidence commit/current PR checkout containing the updated harness, using the binaries built from the pinned trees:

```sh
taskset -c 0 python3 tools/bench_compare.py --baseline /path/to/pr14/fks --candidate /path/to/bold/fks --reference /path/to/original/fks --blocks 31 --output matched.json --baseline-revision PR14_COMMIT --candidate-revision BOLD_COMMIT --reference-revision MAIN_COMMIT --toolchain "FREAK 0.16.1 O3 full LTO; Clang+LLD19.1.7"
```

Qualification uses the original full test suite plus new word-pool host, list-fill, reduction-budget and numerical tests. Exact CLI comparison: 76/76 outputs, statuses and diagnostics. Map and list isolated fuzz batches respectively 500 and 3000 cases, no observed discrepancies. Actual hosted checks and independent review remain required. No change to public compiler/runtime ABI, no production dependency additions, and no new executable-memory or privileged runtime mechanism.
