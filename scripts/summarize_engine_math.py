#!/usr/bin/env python3
"""Verify and summarize matched baseline/candidate engine measurements."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

PRODUCTS = ("fp64", "dot2", "ozaki-i", "ozaki-ii")
FIXTURES = ("nucleation_three", "mW_cubic")
LABEL_ROUTES = ("labels_rows", "labels_csr", "labels_fused")


def report_json(path, data, check):
    """Compare an archived report without overwriting the evidence."""
    content = json.dumps(data, indent=2, allow_nan=False) + "\n"
    if check:
        if path.read_text(encoding="utf-8") != content:
            raise ValueError(f"{path}: report differs from the raw measurements")
    else:
        path.write_text(content, encoding="utf-8")


def abba(values):
    """The central runs time the candidate, the outer runs the baseline."""
    a, b, c, d = values
    if any(not math.isfinite(x) or x <= 0 for x in values):
        raise ValueError(f"missing or invalid timing {values}")
    return {
        "abba": values,
        "baseline": mean((a, d)),
        "candidate": mean((b, c)),
        "speedup": (a + d) / (b + c),
    }


def labels(run):
    rows = {}
    for item in run["labels"]:
        key = (item["file"], item["frame"])
        if key in rows or item["nop"] <= 0:
            raise ValueError(f"invalid frame {key}")
        reference = item["fp64"]
        classes = {}
        for pair in reference["hist"].split(","):
            label, count = map(int, pair.split(":"))
            if label in classes or count <= 0:
                raise ValueError(f"{key} has an invalid histogram")
            classes[label] = count
        if sum(classes.values()) != item["nop"] or not reference["hash"]:
            raise ValueError(f"{key} has incomplete particle labels")
        for mode in PRODUCTS:
            result = item[mode]
            if (not result["same_labels"] or result["hash"] != reference["hash"]
                    or result["hist"] != reference["hist"]):
                raise ValueError(f"{key} has different {mode} labels")
        rows[key] = (item["nop"], reference["hash"], reference["hist"])
    if not rows:
        raise ValueError("empty trajectory corpus")
    return rows


def kernel_timings(run, frames):
    """Index one timing per kernel and trajectory in bench_ozaki."""
    rows = {}
    files = {name for name, _ in frames}
    for row in run["kernels"]:
        if row["kernel"] == "q6_left_vs_pairwise":
            continue  # Accuracy diagnostic, without a timer.
        key = (row["kernel"], row["file"], row["frame"])
        if key in rows or key[1:] not in frames:
            raise ValueError(f"unexpected timing {key}")
        value = row.get("median_ms", 0)
        low, high = row.get("min_ms", value), row.get("max_ms", value)
        if not (0 < low <= value <= high and math.isfinite(high)):
            raise ValueError(f"invalid timing for {key}")
        rows[key] = value
    names = {key[0] for key in rows}
    if not all("chill_plus_" + mode in names for mode in PRODUCTS):
        raise ValueError("missing CHILL+ timing")
    for name in names:
        measured = [file for kernel, file, _ in rows if kernel == name]
        if len(measured) != len(files) or set(measured) != files:
            raise ValueError(f"incomplete corpus for {name}")
    return rows


def corpus(runs):
    reference = labels(runs[0])
    meta = {k: runs[0][k] for k in ("threads", "reps", "warmup_discarded")}
    totals = []
    for run in runs:
        if any(run[k] != v for k, v in meta.items()):
            raise ValueError("benchmark settings differ")
        if labels(run) != reference:
            raise ValueError("frame, particle count, label hash or histogram differs")
        if not run["reductions"]["repro_bit_identical_across_permutations"]:
            raise ValueError("reproducible sum failed the permutation check")
        rows = kernel_timings(run, reference)
        if totals and rows.keys() != totals[0].keys():
            raise ValueError("kernel coverage differs")
        totals.append(rows)

    files = {k[0] for k in reference}
    kernels = {}
    for name in sorted({k[0] for k in totals[0]}):
        keys = sorted(k for k in totals[0] if k[0] == name)
        kernels[name] = abba([math.fsum(run[k] for k in keys) for run in totals])
    canonical = json.dumps(sorted(reference.items()), separators=(",", ":"))
    return {
        **meta,
        "files": len(files),
        "frames": len(reference),
        "particles": sum(x[0] for x in reference.values()),
        "products": list(PRODUCTS),
        "label_records_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "kernel_totals_ms": kernels,
    }


def reductions(runs):
    """The synthetic reduction timings have no file or frame index."""
    return {
        name: abba([run["reductions"][name + "_median_ms"] for run in runs])
        for name in ("left", "pairwise", "neumaier", "repro")
    }


def kernels(paths):
    timings, results = {}, {}
    for path in paths:
        seen = set()
        with path.open(encoding="utf-8") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                key = "/".join(row[name] for name in ("kernel", "product", "reduction"))
                if key in seen:
                    raise ValueError(f"{path}: duplicate {key}")
                seen.add(key)
                results.setdefault(key, []).append(row["value"])
                if not key.startswith("labels_"):
                    timings.setdefault(key, []).append(float(row["median_ns"]))
    if not timings or any(len(v) != 4 for v in results.values()):
        raise ValueError("incomplete kernel runs")
    out = {key: abba(v) for key, v in timings.items()}
    digests = {}
    for key, values in results.items():
        if key.startswith("labels_"):
            kind = key.split("/")[0]
            if len(set(values)) != 1 or not values[0].rstrip(","):
                raise ValueError(f"{key}: different or empty labels")
            digest = hashlib.sha256(values[0].encode()).hexdigest()
            if digests.setdefault(kind, digest) != digest:
                raise ValueError(f"{kind}: label mismatch across products")
            continue
        numeric = [float(v) for v in values]
        if not all(map(math.isfinite, numeric)):
            raise ValueError(f"{key}: nonfinite output")
        out[key]["values"] = numeric
        out[key]["max_abs_difference"] = max(numeric) - min(numeric)
    for route in LABEL_ROUTES:
        for mode in ("fp64", "dot2"):
            if f"{route}/{mode}/left" not in results:
                raise ValueError(f"missing label check for {route}/{mode}")
    if len(set(digests.values())) != 1:
        raise ValueError("label mismatch between neighbour representations")
    return {"median_ns": out, "labels_sha256": digests}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("kernels", type=Path)
    parser.add_argument("--candidate", required=True, help="candidate directory name")
    parser.add_argument("--baseline-ref", required=True)
    parser.add_argument("--candidate-ref", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="Compare against the existing output without writing")
    args = parser.parse_args()
    order = ("base", args.candidate, args.candidate, "base")
    stems = [f"{i}-{arm}" for i, arm in enumerate(order, 1)]
    runs = [json.loads((args.corpus / f"{stem}.json").read_text()) for stem in stems]
    data = {
        "baseline": args.baseline_ref,
        "candidate": args.candidate_ref,
        "corpus": {**corpus(runs), "reduction_ms": reductions(runs)},
        "fixtures": {
            name: kernels([args.kernels / f"{name}-{stem}.tsv" for stem in stems])
            for name in FIXTURES
        },
    }
    report_json(args.output, data, args.check)


if __name__ == "__main__":
    main()
