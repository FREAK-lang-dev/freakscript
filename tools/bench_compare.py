#!/usr/bin/env python3
"""Matched, output-checked process-start-inclusive FreakScript comparison."""
import argparse
import hashlib
import json
import os
import pathlib
import platform
import random
import shutil
import statistics
import subprocess
import sys
import time


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def executable(name):
    path = shutil.which(name)
    if path is None:
        raise SystemExit(f"executable not found: {name}")
    return str(pathlib.Path(path).resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--reference", help="optional earlier FREAK checkpoint in the same cohort")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--blocks", type=int, default=21)
    parser.add_argument("--seed", type=int, default=82)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    parser.add_argument("--toolchain", default="unspecified")
    parser.add_argument("--baseline-revision", default="unspecified")
    parser.add_argument("--candidate-revision", default="unspecified")
    parser.add_argument("--reference-revision", default="unspecified")
    a = parser.parse_args()
    if a.blocks < 1:
        parser.error("--blocks must be positive")
    programs = {"baseline": executable(a.baseline), "candidate": executable(a.candidate), "python": executable(a.python)}
    if a.reference:
        programs["reference"] = executable(a.reference)
    bench = pathlib.Path(__file__).resolve().parent.parent / "bench"
    workloads = sorted(p.stem for p in bench.glob("*.py") if p.with_suffix(".fks").is_file())
    if not workloads:
        raise SystemExit("no paired workloads found")
    rng = random.Random(a.seed)
    rows = []
    fixtures = {}
    env = dict(os.environ, FREAKSCRIPT_PLAIN="1")
    for name in workloads:
        py, fks = bench / (name + ".py"), bench / (name + ".fks")
        fixtures[name] = {"fks_sha256": digest(fks), "python_sha256": digest(py)}
        commands = {k: [exe, str(py if k == "python" else fks)] for k, exe in programs.items()}
        expect = subprocess.run(commands["python"], capture_output=True, check=True, env=env).stdout
        fixtures[name]["stdout_sha256"] = hashlib.sha256(expect).hexdigest()
        for k, cmd in commands.items():
            if subprocess.run(cmd, capture_output=True, check=True, env=env).stdout != expect:
                raise SystemExit(f"{name} / {k}: warmup output differs")
        for block in range(a.blocks):
            order = list(commands)
            rng.shuffle(order)
            for k in order:
                start = time.perf_counter_ns()
                r = subprocess.run(commands[k], capture_output=True, check=True, env=env)
                elapsed = (time.perf_counter_ns() - start) / 1e6
                if r.stdout != expect:
                    raise SystemExit(f"{name} / {k} / block {block}: output differs")
                rows.append({"workload": name, "block": block, "position": order.index(k), "variant": k, "wall_ms": elapsed})
    results = {}
    for name in workloads:
        results[name] = {}
        for k in programs:
            vals = [r["wall_ms"] for r in rows if r["workload"] == name and r["variant"] == k]
            med = statistics.median(vals)
            results[name][k] = {"median_ms": med, "min_ms": min(vals), "max_ms": max(vals), "mad_ms": statistics.median(abs(x - med) for x in vals)}
        print(name, " ".join(f"{k}={v['median_ms']:.3f}ms" for k, v in results[name].items()))
    evidence = {"toolchain": a.toolchain, "baseline_revision": a.baseline_revision, "candidate_revision": a.candidate_revision, "reference_revision": a.reference_revision, "platform": platform.platform(), "python_version": subprocess.check_output([programs["python"], "--version"], text=True).strip(), "executables": {k: {"name": pathlib.Path(v).name, "sha256": digest(v)} for k, v in programs.items()}, "blocks": a.blocks, "seed": a.seed, "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None, "fixtures": fixtures, "summary": results, "rows": rows}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    main()
