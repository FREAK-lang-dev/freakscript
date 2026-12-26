# Bulk VM operations: matched qualification checkpoint (2026-12-27)

Experimental Linux x86-64 results on unchanged benchmark fixtures: AMD EPYC 9V45, Debian 13, FREAK 0.16.1 IRBuilder/O3/full LTO, Debian Clang + LLD 19.1.7, CPython 3.12.16, CPU-affinity pin, 31 randomized matched blocks per workload. These 868 ordinary timing rows are the four-variant subset of a five-variant experiment that also measured a separate opt-in native scalar lab. The native tier is **not part of this PR, not enabled by these changes**, and is not included in the table or raw ordinary subset. Every stdout byte validated. Process start included. Raw data and executable/fixture identities: [matched-31.json](matched-31.json).

Exact baseline main `747c22fc8ff7f1928613a03242cd1a5e582a8ff456d5bafb7e443f94c3e65c82`, tree `413644bac30c9702b6a0d81493a25b3c464cdf6babc9d15eea0e23b2ecfdbce1`; exact tested candidate code tree `a580310ad9eaeba6869b47696891a65b514657bb9317bbb47373a1cf7cc63fe1`, source SHA-256 `ce35644f9256e2207c690c7e5ac9a39d67ea875e7bb497c898a1510477041e71` (prior to evidence-only commit). Original main `5d767413c815e5df08bcacfa70c95df5c4307a66b9235545035e24caadb2143f` was rebuilt on the same runner. Do not combine incompatible cohorts.

| Workload | Original main ms | Prior #15 ms | Bulk candidate ms | CPython ms | Python/bulk | Prior/bulk |
|---|---:|---:|---:|---:|---:|---:|
| collections | 85.198 | 35.495 | 11.801 | 38.515 | 3.26× | 3.01× |
| fib | 21.502 | 18.935 | 18.987 | 22.921 | 1.21× | 1.00× |
| loop | 32.585 | 2.907 | 3.095 | 61.761 | 19.96× | 0.94× |
| mandel | 20.515 | 15.174 | 14.860 | 20.834 | 1.40× | 1.02× |
| methods | 17.409 | 15.321 | 15.858 | 22.112 | 1.39× | 0.97× |
| objects | 25.500 | 23.299 | 23.450 | 38.042 | 1.62× | 0.99× |
| sieve | 32.049 | 16.578 | 10.367 | 24.946 | 2.41× | 1.60× |

All seven median wins over Python and 217/217 pair wins in this sample. Collections 3.01× faster than #15, sieve 1.60× faster. Some other workloads have small regressions (integer loop, methods, objects); no universal speedup claim.

## Isolated attribution and correctness

- **Chunked appends and checked list traversal.** The producer proves an affine/direct append or integer list-sum body, runtime confirms exact native-method cache identity and actual list/operand invariants. Appends consume existing spare capacity only; ordinary execution handles each growth and GC boundary. For mixed or overflowing sums native work stops before the failing iteration, preserving all prior writes and original diagnostics. Active step/memory budgets always use the original path. Report-only counters showed 199,984 direct appended cells on sieve, approximately 1.60M dispatches removed; collections 199,983 direct affine appends and 199,999 checked sum cells, approximately 2.60M dispatches removed. 166 exact budget, arena, and GC controls; 3,000 fuzz seeds, zero discrepancies, one seed remained inconclusive due to identical resource exhaustion on both.
- **Qualified empty-map range.** A counted loop proven to render its distinct decimal induction value exactly once with invariant affixes, direct RHS, and no other work can reserve a new empty map and populate it with exact bytes in insertion order. Runtime guards actual empty map, short NUL-free word affixes, positive bounded stride, integer overflow and active budgets; otherwise executes the original bytecode. Decimal rendering is injective over the admitted range, so no previous equal key can exist; collisions still probe to an empty slot. Invariant affixes and RHS remain rooted across reserve/collection. Native reserve replaces repeated arena growth, changing physical memory/accounting in the unbudgeted lane only. Report-only witness admitted exactly 50,000 iterations on untouched collections, and 5 expected regression cases; 120 independent Python randomized signed/stride/affix cases (47 admitted, 73 refused/fell back) matched exact ordered JSON on both tested backends. Isolated cumulative allocation requests 102.66 → 27.78 MB (73% less), not RSS. 500 fuzz seeds, zero discrepancies.

Exact composed CLI controls: 81/81 on initial LLVM candidate. Original benchmark fixtures are unchanged; no benchmark names, constants or expected results are consulted for eligibility. Preserve independent review and hosted qualification before promotion.

## Reproduce

Build all three ordinary versions from their pinned source trees with the same compiler:

```sh
cd cli
freak build --O3 --flto -o /path/to/fks
```

Run from the evidence commit/current PR checkout containing the harness:

```sh
taskset -c 0 python3 tools/bench_compare.py --baseline /path/to/prior/fks --candidate /path/to/bulk/fks --reference /path/to/original/fks --blocks 31 --output matched.json --baseline-revision PRIOR --candidate-revision BULK --reference-revision ORIGINAL --toolchain "FREAK 0.16.1 O3 full LTO; Clang+LLD19.1.7"
```

This command measures a four-variant reproduction. The supplied raw samples retain their original five-variant block positions.
