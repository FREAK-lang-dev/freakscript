# Experimental game primitives — report-only measurements

Linux x86-64 on AMD EPYC 9V45, official FREAK 0.16.1 V3.5 IRBuilder O2
(hash-verified Linux release archive
`447bc0cc8912eae19df1e1931e436367a886a8bfc915f1715464b305e3dc932d`).
Device and display work are excluded. No release-wide speedup inferred.

## Four-voice mix

1,000 240-frame blocks (5 ms of 48 kHz stereo output), all four voices
active with independent looping handles and gains, mono and stereo at
44.1/48 kHz. Every one of 480,000 output samples matched the exact
constant-source mixed control. Raw nanoseconds in audio-four-voices-ns.txt.
Target input signal is constant for this work-count test; it is not music
or a representative real-world audio quality benchmark.

Min/median/P95/max: **30.205 / 30.766 / 55.053 / 1127.117 µs**. These are native mixer block timings, not audio device or end-to-end playback latency.

Reproduce:
```sh
freak build tests/audio_test.fk --O2 -o /tmp/fks-audio-bench
/tmp/fks-audio-bench --bench
```

## Sprite blit

160×90 indexed framebuffer, 100 sprites per timing row, five order-rotated
repetitions per size and treatment, exact pixel output and write counts
matched after every row. Raw columns: size, repetition, treatment, elapsed ns,
written pixels. The checked script loop independently checks all source
and clipped-destination cells; the naive script omits those checks. The native
implementation validates the same source and destination closure with no
full-frame rescan on every sprite. Compare these cohorts only.

| Sprite | Native ms | Naive ms | Checked ms | vs naive | vs checked |
|---|---:|---:|---:|---:|---:|
| 8×8 | 0.0846 | 1.5932 | 10.2454 | 18.84× | 121.17× |
| 16×16 | 0.2176 | 5.9580 | 27.8774 | 27.38× | 128.11× |
| 32×32 | 0.6800 | 21.1646 | 111.8552 | 31.12× | 164.49× |

To reproduce in an isolated checkout, temporarily register
`game_blit_bench = "bench/blit_bench.fk"` under the manifest's [tests] block
(never run timing as a required CI threshold), build
`freak build bench/blit_bench.fk --O2` and execute the generated benchmark.
Full-frame presentation costs are not included.

## Windows compile-only qualification

Official LLVM-MinGW 20261215 UCRT x86-64 Linux host archive:
`7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be`
(SHA256 matched upstream release digest). Native adapter compiled with
Clang 23.1.8 using Windows headers; FREAK textual LLVM O2 generated and linked
a complete PE x86-64 host with WINMM.dll's six waveform output functions.
The earlier MSVCRT toolchain attempt was rejected by FREAK's UCRT requirement
(`_configure_wide_argv` unavailable), not worked around or presented as a
valid link. Device execution, latency and underrun behavior remain unverified.
