#!/usr/bin/env python3
"""Check the controlled Q_l comparison and print medians in milliseconds."""

import csv
import math
import re
import statistics
import sys
from itertools import product
from pathlib import Path

PROCESSES = "a1 b1 b2 a2 b3 a3 a4 b4 b5 a5 a6 b6 a7 b7 b8 a8".split()
INPUTS = {
    "input/traj/cubic-real-7.fixture.lammpstrj": 4096,
    "input/traj/mW_cubic.lammpstrj": 4096,
    "input/traj/nucleation_f1.lammpstrj": 4096,
    "input/traj/clathrate-thf.lammpstrj": 4352,
}
PRODUCTS = ("fp64", "dot2", "ozaki-i", "ozaki-ii", "repro")
ORDERS = ("3", "12")


def summarize(path):
    expected = set(product(PROCESSES, INPUTS, PRODUCTS, ORDERS))
    results = {}
    digests = set()
    with path.open(newline="", encoding="utf-8") as data:
        for row in csv.DictReader(data):
            key = row["process"], row["input"], row["product"], row["order"]
            if key not in expected or key in results:
                raise ValueError(f"unexpected or duplicate measurement {key}")
            t = float(row["median_ms"])
            if int(row["sites"]) != INPUTS[row["input"]] or not (0 < t < math.inf):
                raise ValueError(f"invalid site count or time {key}")
            results[key] = t
            digests.add(row["sha256"])
    if results.keys() != expected:
        raise ValueError(f"missing {len(expected - results.keys())} measurements")
    if len(digests) != 1 or not re.fullmatch("[a-f0-9]{64}", next(iter(digests))):
        raise ValueError("require one common SHA-256 digest of both Q_l arrays")
    print("SHA-256", digests.pop())
    print("product order A_ms B_ms A/B")
    for mode, order in product(PRODUCTS, ORDERS):
        a, b = (
            statistics.median(
                sum(results[p, f, mode, order] for f in INPUTS)
                for p in PROCESSES
                if p[0] == arm
            )
            for arm in "ab"
        )
        print(mode, order, f"{a:.4f} {b:.4f} {a / b:.4f}")


if __name__ == "__main__":
    archive = Path(__file__).with_name("runs.csv")
    summarize(Path(sys.argv[1]) if len(sys.argv) > 1 else archive)
