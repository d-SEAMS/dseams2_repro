#!/usr/bin/env python3
"""Paired ABBA (off, latest, latest, off) benchmark & parity harness for d-SEAMS bindings."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
import subprocess
import sys
from pathlib import Path


PRODUCTS = ("fp64", "dot2", "ozaki-i", "ozaki-ii")
SUMS = ("left", "pairwise", "neumaier", "repro")


def parse_last_json(stdout: str, label: str) -> dict:
    lines = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
    for ln in reversed(lines):
        if ln.startswith("{") and ln.endswith("}"):
            return json.loads(ln)
    raise RuntimeError(f"{label}: worker produced no JSON payload:\n{stdout}")


def published_signature(stdout: str, label: str) -> dict | None:
    """One byte per atom in trajectory order, with explicit frame boundaries."""
    marker = "PUBLISHED_CHILL_PLUS "
    frames = [line[len(marker):] for line in stdout.splitlines() if line.startswith(marker)]
    if not frames:
        return None
    if any(not row or set(row) - set("012345678") for row in frames):
        raise ValueError(f"{label}: invalid published CHILL+ label")
    return {
        "frame_sizes": [len(row) for row in frames],
        "frame_sha256": [hashlib.sha256(bytes(map(int, row))).hexdigest() for row in frames],
    }


def run_worker(cmd: list[str], extra_env: dict[str, str], label: str) -> dict:
    env = os.environ.copy()
    env.update(extra_env)
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"{label} failed (rc={proc.returncode})\n"
            f"CMD: {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\n"
            f"STDERR:\n{proc.stderr}"
        )
    result = parse_last_json(proc.stdout, label)
    median = float(result["median_ms"])
    if not math.isfinite(median) or median <= 0:
        raise ValueError(f"{label}: invalid median time {median}")
    if not result["labels_sha256"] or not result["counts"] or result["total_atoms"] <= 0:
        raise ValueError(f"{label}: empty classification result")
    published = published_signature(proc.stdout, label)
    if published is not None:
        result["published_chill_plus"] = published
    return result


def same_labels(result: dict, reference: dict) -> bool:
    return (
        all(result[k] == reference[k] for k in ("labels_sha256", "counts", "total_atoms"))
        and result.get("published_chill_plus") == reference.get("published_chill_plus")
    )


def check_eb_log(path: Path | None) -> dict:
    if path is None or not path.is_file():
        return {"checked": False, "clean": False, "log": path.name if path else ""}
    text = path.read_text(encoding="utf-8", errors="replace")
    clean = "eb-local check: no problems" in text
    return {"checked": True, "clean": clean, "log": path.name}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run paired ABBA binding proof (off vs latest rgsafemath)")
    parser.add_argument("--binding", required=True)
    parser.add_argument("--language", required=True)
    parser.add_argument("--off-cmd", required=True, help="JSON list of argv for off arm")
    parser.add_argument("--latest-cmd", required=True, help="JSON list of argv for latest rgsafemath arm")
    parser.add_argument("--off-env", default="{}", help="JSON dict of extra env vars for off arm")
    parser.add_argument("--latest-env", default="{}", help="JSON dict of extra env vars for latest rgsafemath arm")
    parser.add_argument("--modes", nargs="+", default=PRODUCTS)
    parser.add_argument(
        "--check-repro", action="store_true",
        help="Check the latest engine's reproducible product against the FP64 control",
    )
    parser.add_argument("--sum-mode", choices=SUMS, default="repro")
    parser.add_argument(
        "--check-sums", action="store_true",
        help="Compare all five products and four sums on the enabled engine with the FP64 control",
    )
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--eb-check", default="")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if args.check_sums and not args.check_repro:
        parser.error("--check-sums requires --check-repro")
    if args.check_repro and "fp64" not in args.modes:
        parser.error("--check-repro requires an fp64 control")
    if "repro" in args.modes:
        parser.error("the off arm has no reproducible product, use --check-repro")
    if args.threads <= 0 or len(set(args.modes)) != len(args.modes):
        parser.error("thread count must be positive and modes must be unique")
    off_cmd = json.loads(args.off_cmd)
    latest_cmd = json.loads(args.latest_cmd)
    off_env_base = json.loads(args.off_env)
    latest_env_base = json.loads(args.latest_env)

    common_env = {
        "SEAMS_SUM": args.sum_mode,
        "OMP_NUM_THREADS": str(args.threads),
        "OMP_PROC_BIND": "close",
        "OMP_PLACES": "cores",
        "DSEAMS_NO_CITE": "1",
    }

    mode_results = {}
    observed = {}
    reference = None
    all_modes_parity = True

    for mode in args.modes:
        mode_env = {**common_env, "SEAMS_PRODUCT": mode}
        abba_seq = [
            ("off", "r1", off_cmd, {**off_env_base, **mode_env}),
            ("latest", "r1", latest_cmd, {**latest_env_base, **mode_env}),
            ("latest", "r2", latest_cmd, {**latest_env_base, **mode_env}),
            ("off", "r2", off_cmd, {**off_env_base, **mode_env}),
        ]
        runs = {"off": [], "latest": []}
        for arm, rep_tag, cmd, env_map in abba_seq:
            res = run_worker(cmd, env_map, f"{args.binding}/{mode}/{arm}/{rep_tag}")
            runs[arm].append(res)

        control = runs["off"][0]
        observed[mode, args.sum_mode] = runs["latest"][0]
        if reference is None:
            reference = control
        arm_parity = all(
            same_labels(r, control) for arm in ("off", "latest") for r in runs[arm]
        )
        cross_mode_parity = arm_parity and same_labels(control, reference)
        if not cross_mode_parity:
            all_modes_parity = False

        off_ms = statistics.mean(float(r["median_ms"]) for r in runs["off"])
        latest_ms = statistics.mean(float(r["median_ms"]) for r in runs["latest"])
        speedup = off_ms / latest_ms

        mode_results[mode] = {
            "off_r1_ms": float(runs["off"][0]["median_ms"]),
            "off_r2_ms": float(runs["off"][1]["median_ms"]),
            "latest_r1_ms": float(runs["latest"][0]["median_ms"]),
            "latest_r2_ms": float(runs["latest"][1]["median_ms"]),
            "off_ms": off_ms,
            "latest_ms": latest_ms,
            "speedup_latest_vs_off": speedup,
            "arm_parity": arm_parity,
            "cross_mode_parity": cross_mode_parity,
            "labels_sha256": control["labels_sha256"],
            "counts": control["counts"],
            "total_atoms": control["total_atoms"],
            "off_extra": runs["off"][0].get("extra", {}),
            "latest_extra": runs["latest"][0].get("extra", {}),
        }

        if "published_chill_plus" in control:
            mode_results[mode]["published_chill_plus"] = control["published_chill_plus"]

    repro = None
    if args.check_repro:
        env = {**latest_env_base, **common_env, "SEAMS_PRODUCT": "repro", "SEAMS_SUM": "repro"}
        samples = [
            run_worker(latest_cmd, env, f"{args.binding}/repro/latest/r{i}") for i in (1, 2)
        ]
        observed["repro", "repro"] = samples[0]
        match = all(same_labels(r, mode_results["fp64"]) for r in samples)
        all_modes_parity &= match
        repro = {
            "cross_mode_parity": match,
            "labels_sha256": samples[0]["labels_sha256"],
            "counts": samples[0]["counts"],
            "total_atoms": samples[0]["total_atoms"],
            "latest_ms": [float(r["median_ms"]) for r in samples],
        }

        if "published_chill_plus" in samples[0]:
            repro["published_chill_plus"] = samples[0]["published_chill_plus"]

    if args.check_sums:
        # Reuse the measured classifications. Run the other combinations
        # outside the timed sequence and retain only the label evidence.
        sum_checks = {}
        for product in (*PRODUCTS, "repro"):
            sum_checks[product] = {}
            for reduction in SUMS:
                result = observed.get((product, reduction))
                label = f"{args.binding}/{product}/{reduction}"
                if result is None:
                    env = {**latest_env_base, **common_env,
                           "SEAMS_PRODUCT": product, "SEAMS_SUM": reduction}
                    result = run_worker(latest_cmd, env, label)
                if not same_labels(result, mode_results["fp64"]):
                    sys.stderr.write(f"{label}: classifications differ from FP64\n")
                    all_modes_parity = False
                sum_checks[product][reduction] = {
                    key: result[key] for key in
                    ("labels_sha256", "counts", "total_atoms", "published_chill_plus") if key in result
                }

    eb_info = check_eb_log(Path(args.eb_check) if args.eb_check else None)

    oz2 = mode_results.get("ozaki-ii")
    fp64 = mode_results.get("fp64")
    oz2_sp = float(oz2["speedup_latest_vs_off"]) if oz2 else None
    fp64_sp = float(fp64["speedup_latest_vs_off"]) if fp64 else None

    payload = {
        "binding": args.binding,
        "language": args.language,
        "status": "ok" if all_modes_parity else "parity_mismatch",
        "threads": args.threads,
        "sum_mode": args.sum_mode,
        "all_modes_parity": all_modes_parity,
        "efficacy": {
            "ozaki2_speedup": oz2_sp,
            "ozaki2_faster": (oz2_sp is not None and oz2_sp > 1.0),
            "fp64_speedup": fp64_sp,
            "fp64_no_regression": (fp64_sp is not None and fp64_sp >= 0.85),
        },
        "eb_check": eb_info,
        "modes": mode_results,
    }

    if repro is not None:
        payload["repro"] = repro
    if args.check_sums:
        payload["sum_checks"] = sum_checks
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    if not all_modes_parity:
        sys.stderr.write(f"PARITY MISMATCH in {args.binding}!\n")
        return 1
    if eb_info["checked"] and not eb_info["clean"]:
        sys.stderr.write(f"eb-local check FAILED for {args.binding}: {eb_info['log']}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
