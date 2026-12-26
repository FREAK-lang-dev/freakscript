#!/usr/bin/env python3
"""Summarize real device-probe CSV. Driver cursor is NOT audible latency."""
import csv
import math
import statistics
import sys
from pathlib import Path


def percentile(values, p):
    s = sorted(values)
    return s[max(0, math.ceil(len(s) * p / 100) - 1)]


def read_probe(path):
    raw = Path(path).read_bytes()
    text = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8-sig")
    lines = text.splitlines()
    meta = {}
    markers = {}
    rows = []
    for line in lines:
        if line.startswith("# rate="):
            meta = {k: int(v) for k, v in (x.split("=", 1) for x in line[2:].split(", "))}
        elif line.startswith("# marker_driver_cursor_ns_lower="):
            markers = {k: int(v) for k, v in (x.split("=", 1) for x in line[2:].split(", "))}
        elif line and not line.startswith("#"):
            rows.append(line)
    if not meta or not rows:
        raise ValueError("missing probe metadata or table")
    values = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(rows)]
    if len(values) != meta["submitted"]:
        raise ValueError("truncated measurement rows")
    if any(v["block"] != i for i, v in enumerate(values)):
        raise ValueError("nonconsecutive block rows")
    return meta, markers, values


def main():
    if len(sys.argv) < 2:
        print("usage: analyze.py result.csv [more.csv...]", file=sys.stderr)
        return 2
    for name in sys.argv[1:]:
        m, marker, rows = read_probe(name)
        expected = m["seconds"] * 1000 // m["block_ms"]
        print(f"{Path(name).name}: {m['block_ms']} ms x {m['depth']} slots, "
              f"{len(rows)}/{expected} blocks, queue-drain candidates {m['drain_candidates']}, "
              f"timeouts {m['timeouts']}")
        for key in ("mix_ns", "submit_ns", "cursor_query_ns"):
            v = [r[key] / 1000 for r in rows]
            print(f"  {key[:-3]} µs: P50 {statistics.median(v):.3f}, "
                  f"P95 {percentile(v,95):.3f}, P99 {percentile(v,99):.3f}, max {max(v):.3f}")
        pending = [1000 * r["pending_frames"] / m["rate"] for r in rows if r["pending_frames"] >= 0]
        if pending:
            print(f"  driver-reported queue ahead of submission ms: "
                  f"P50 {statistics.median(pending):.3f}, P95 {percentile(pending,95):.3f}, "
                  f"max {max(pending):.3f}; cursor unavailable observations {m['cursor_unavailable']}")
        else:
            print("  driver-reported queue ahead of submission: unavailable")
        if marker:
            lo=marker["marker_driver_cursor_ns_lower"]/1e6
            hi=marker["upper"]/1e6
            if lo > hi or lo < 0:
                raise ValueError("invalid cursor bracket")
            print(f"  play request -> reported stream cursor marker: [{lo:.3f}, {hi:.3f}] ms")
        else:
            print("  marker cursor interval: unavailable")
        print("  This is not a measurement of speaker/audible latency.")
        if len(rows) != expected:
            print("  INCOMPLETE run: not qualified", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
