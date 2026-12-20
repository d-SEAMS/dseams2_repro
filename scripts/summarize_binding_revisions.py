#!/usr/bin/env python3
"""Check the two release orders against the CHILL reference and emit timings."""

import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import sys
from pathlib import Path

from run_binding_abba import PRODUCTS, same_labels

REFERENCE = Path(__file__).resolve().parents[1] / "results" / "reference"
CAMPAIGN = REFERENCE / "zen5-binding-revisions-219"
BACKENDS = REFERENCE / "zen5-rgsafemath-v090"
INTERFACES = ("cli", "fortran", "julia", "lua", "python", "r", "rust")
ORDERS = ("abba", "baab")
VERSIONS = {"a": "2.18.8", "b": "2.19.0"}
VERSION_KEY = {
    "fortran": "seams_version",
    "python": "pydseams_version",
    "r": "dseams_version",
    "rust": "seams_version",
}


def checksums(root):
    manifest = {}
    for line in (root / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        if name in manifest:
            raise ValueError(f"duplicate manifest entry {name}")
        manifest[name] = digest
    return manifest


def read_record(root, name, manifest):
    data = (root / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest[name]:
        raise ValueError(f"incorrect checksum for {name}")
    return json.loads(data)


def process_median(record, reference, interface, arm):
    if not same_labels(record, reference):
        raise ValueError("classification differs from reference")
    key = VERSION_KEY.get(interface)
    if key and record["extra"][key] != VERSIONS[arm]:
        raise ValueError(f"expected {key} {VERSIONS[arm]}")
    if interface == "cli" and record["extra"]["rgsafemath_enabled"] is not True:
        raise ValueError("rgsafemath disabled")
    times = record["times_ms"]
    if len(times) != 5 or not all(math.isfinite(x) and x > 0 for x in times):
        raise ValueError("expected five positive finite timings")
    midpoint = statistics.median(times)
    # Some workers print individual calls and their mean to six decimals.
    if record["median_ms"] != midpoint or not math.isclose(
        record["mean_ms"], statistics.fmean(times), abs_tol=1e-6, rel_tol=0
    ):
        raise ValueError("process statistics do not match the five calls")
    return midpoint


def compare(records, reference, interface, product):
    pooled = {"a": [], "b": []}
    ratios = []
    for order in ORDERS:
        batch = records[order][product]
        medians = {"a": [], "b": []}
        for arm, record in zip(order, batch[order], strict=True):
            median = process_median(record, reference, interface, arm)
            medians[arm].append(median)
            pooled[arm].append(median)
        ratio = statistics.fmean(medians["a"]) / statistics.fmean(medians["b"])
        if not math.isclose(ratio, batch["ratio"], rel_tol=1e-14):
            raise ValueError(f"{order} ratio disagrees with process medians")
        ratios.append(ratio)
    a, b = (statistics.fmean(pooled[arm]) for arm in VERSIONS)
    return a, b, *ratios, a / b


def summarize(campaign=CAMPAIGN):
    raw = checksums(campaign)
    names = {f"{order}/{name}.json" for order in ORDERS for name in INTERFACES}
    if set(raw) != names:
        raise ValueError("expected one record per interface and order")
    signed = checksums(BACKENDS)
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        ["binding", "product", "v2.18.8_ms", "v2.19.0_ms", "abba_ratio", "baab_ratio", "ratio"]
    )
    published = None
    for name in INTERFACES:
        reference = read_record(BACKENDS, f"bindings/{name}.json", signed)["modes"]["fp64"]
        if published is None:
            published = reference["published_chill_plus"]
        if not published or reference["published_chill_plus"] != published:
            raise ValueError(f"{name} disagrees on published CHILL+ frame labels")
        records = {}
        for order in ORDERS:
            data = read_record(campaign, f"{order}/{name}.json", raw)
            if set(data) != set(PRODUCTS):
                raise ValueError(f"unexpected products for {order}/{name}")
            records[order] = data
        for product in PRODUCTS:
            try:
                values = compare(records, reference, name, product)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{name}/{product} {exc}") from exc
            writer.writerow([name, product, *(f"{value:.6f}" for value in values)])
    return output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the committed CSV")
    parser.add_argument("--campaign", type=Path, default=CAMPAIGN, help="two-order dataset")
    args = parser.parse_args()
    summary = summarize(args.campaign)
    if args.check:
        if (args.campaign / "summary.csv").read_text() != summary:
            sys.exit("summary.csv disagrees with the archived measurements")
        print(f"{len(INTERFACES) * len(PRODUCTS)} comparisons verified")
    else:
        sys.stdout.write(summary)


if __name__ == "__main__":
    main()
