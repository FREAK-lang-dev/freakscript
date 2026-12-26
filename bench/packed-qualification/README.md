# Packed framebuffers (report-only)

Official hash-verified FREAK 0.16.1 V3.5 IRBuilder O2 on AMD EPYC 9V45 Linux.
Matched 160×90 indexed framebuffer, 24 clipped 16×16 sprites/frame, full clear
and complete indexed RGBA presentation. Five alternating repetitions ×
100 frames per route. Exact RGBA bytes checked outside the timed interval;
1,000 successful frames in total.

Median sample mean: List 0.801 ms/frame, PixelBuffer 0.153 ms/frame, 5.25×.
Sample mean ranges: List 0.773–1.223 ms; packed 0.151–0.231 ms.
Live arena cells after collection: List 16,640; packed 916 in the actual
workload (18.2×); for equal fixed allocated capacity a 16,384-pixel buffer
uses 1,024 16-byte arena cells, versus 16,384 cells for a List (16×).
Object metadata lives separately; this is pixel payload, not process RSS.

Raw columns in packed-bench.csv: repetition, route (0 List/1 packed),
iterations, elapsed nanoseconds, live arena cells. Native wide timing
and allocation guarantees are not inferred from unrelated workloads.

Run in an isolated checkout: temporarily add `game_packed_bench = "bench/packed_bench.fk"`
to the manifest test section, build `freak build bench/packed_bench.fk --O2`
and execute the resulting program from the checkout. No timing threshold
is required in CI.
