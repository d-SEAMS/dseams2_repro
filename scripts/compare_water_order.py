#!/usr/bin/env python3
"""Compare tetrahedral order and the local structure index in two Python wheels."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter_ns

VERSIONS = {"a": "2.19.0", "b": "2.19.1"}
ORDER = "abbabaab"
CASES = {"bulk": 256, "tilt": 512, "water": 4096}
SEED = 425827
REPEATS = 11
TOLERANCE = 5e-12


def measure(version):
    import numpy as np
    import pydseams

    if pydseams.__version__ != version:
        raise ValueError(f"loaded {pydseams.__version__}, expected {version}")
    rng = np.random.default_rng(SEED)
    data = {}
    for label, n in CASES.items():
        length = (n / 0.033) ** (1 / 3)
        xy, xz, yz = (
            np.array([0.22, -0.14, -0.08]) * length
            if label == "tilt"
            else (0.0, 0.0, 0.0)
        )
        cell = np.array([[length, 0, 0], [xy, length, 0], [xz, yz, length]])
        low = np.array([0.0, -2.0, 1.0])
        offset = np.array([min(0, xy, xz, xy + xz), min(0, yz), 0])
        bounds = [length] * 3
        if label == "tilt":
            bounds = [
                length + max(0, xy, xz, xy + xz) - offset[0],
                length + max(0, yz) - offset[1],
                length,
                xy,
                xz,
                yz,
            ]
        xyz = rng.random((n, 3)) @ cell + (low - offset)
        frame = pydseams.Frame.from_arrays(
            xyz, bounds, numbers=np.arange(n) % 3 + 1, box_low=low.tolist()
        )
        for kind, method, cut in (
            ("q", frame.tetrahedral_q, None),
            ("lsi", frame.local_structure_index, 3.7),
        ):
            ref = method(cutoff=cut).copy()
            times = []
            for _ in range(REPEATS):
                start = perf_counter_ns()
                result = method(cutoff=cut)
                times.append(perf_counter_ns() - start)
                np.testing.assert_array_equal(result, ref)
            if ref.shape != (n,) or np.any(np.isinf(ref)):
                raise ValueError(f"invalid array for {label} {kind}")
            data[f"{label}_{kind}"] = {
                "times_ns": times,
                "values": [None if np.isnan(x) else float(x) for x in ref],
                "input_sha256": hashlib.sha256(xyz.astype("<f8").tobytes()).hexdigest(),
            }
    return data


def wheel(arm):
    version = VERSIONS[arm]
    cmd = [
        "uv",
        "run",
        "--no-project",
        "--no-build",
        "--python",
        "3.12",
        "--with",
        f"pydseamslib=={version}",
        "--with",
        "numpy==2.5.5",
    ]
    if arm == "a":
        cmd += ["--with", "linkcell==0.8.7", "--with", "minimage==0.3.3"]
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("SEAMS_", "DSEAMS_"))
        and k not in {"LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONPATH", "PYTHONHOME"}
    }
    env.update(
        SEAMS_PRODUCT="fp64",
        SEAMS_SUM="left",
        DSEAMS_NO_CITE="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        RAYON_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
    )
    result = subprocess.check_output(
        [*cmd, "python", "-I", __file__, "--worker", version], env=env, text=True
    )
    return {"version": version, "cases": json.loads(result)}


def summarize(runs):
    if [r["version"] for r in runs] != [VERSIONS[a] for a in ORDER]:
        raise ValueError("expected 2.19.0 and 2.19.1 in ABBA and BAAB order")
    cases = {
        f"{label}_{metric}": n for label, n in CASES.items() for metric in ("q", "lsi")
    }
    if any(run["cases"].keys() != cases.keys() for run in runs):
        raise ValueError("missing or unexpected case")
    summary = {}
    for key, n in cases.items():
        ref = runs[0]["cases"][key]
        values = ref["values"]
        if len(values) != n or not any(x is not None for x in values):
            raise ValueError(f"invalid reference for {key}")
        if len(ref["input_sha256"]) != 64 or any(
            c not in "0123456789abcdef" for c in ref["input_sha256"]
        ):
            raise ValueError(f"invalid input checksum for {key}")
        times = {"a": [], "b": []}
        max_error = 0.0
        for arm, run in zip(ORDER, runs):
            case = run["cases"][key]
            samples = case["times_ns"]
            if len(samples) != REPEATS or any(
                type(t) is not int or t <= 0 for t in samples
            ):
                raise ValueError(f"invalid timing for {key}")
            times[arm].append(statistics.median(samples))
            if case["input_sha256"] != ref["input_sha256"] or len(case["values"]) != n:
                raise ValueError(f"mismatched input or length for {key}")
            for i, (x, y) in enumerate(zip(values, case["values"])):
                if x is None and y is None:
                    continue
                if (
                    x is None
                    or y is None
                    or not math.isfinite(x)
                    or not math.isfinite(y)
                    or not math.isclose(x, y, rel_tol=0, abs_tol=TOLERANCE)
                ):
                    raise ValueError(f"{key} differs at site {i}: {x} vs {y}")
                max_error = max(max_error, abs(x - y))
        a, b = (statistics.fmean(times[arm]) / 1e6 for arm in "ab")
        summary[key] = {
            "prior_ms": a,
            "candidate_ms": b,
            "speedup": a / b,
            "max_error": max_error,
            "finite": sum(x is not None for x in values),
        }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument(
        "--output", type=Path, help="write raw samples, site values and timings"
    )
    command.add_argument("--check", type=Path, help="verify a saved experiment offline")
    command.add_argument("--worker", choices=VERSIONS.values(), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(measure(args.worker), allow_nan=False))
        return
    if args.check:
        saved = json.loads(args.check.read_text())
        summary = summarize(saved["runs"])
        if summary != saved["summary"]:
            raise ValueError("stored summary differs from measurements")
    else:
        runs = [wheel(arm) for arm in ORDER]
        summary = summarize(runs)
        with args.output.open("x") as stream:
            json.dump(
                {"runs": runs, "summary": summary}, stream, allow_nan=False, indent=2
            )
            stream.write("\n")
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
