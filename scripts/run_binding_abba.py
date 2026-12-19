#!/usr/bin/env python3
"""Paired ABBA (off, latest, latest, off) benchmark & parity harness for d-SEAMS bindings."""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path


def parse_last_json(stdout: str, label: str) -> dict:
    lines = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
    for ln in reversed(lines):
        if ln.startswith("{") and ln.endswith("}"):
            return json.loads(ln)
    raise RuntimeError(f"{label}: worker produced no JSON payload:\n{stdout}")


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
    return parse_last_json(proc.stdout, label)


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
    parser.add_argument("--modes", nargs="+", default=["fp64", "dot2", "ozaki-ii"])
    parser.add_argument("--sum-mode", default="repro")
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--eb-check", default="")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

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
    ref_digest = None
    ref_counts = None
    all_modes_parity = True

    for mode in args.modes:
        mode_env = {**common_env, "SEAMS_PRODUCT": mode}
        abba_seq = [
            ("off", "r1", off_cmd, {**mode_env, **off_env_base}),
            ("latest", "r1", latest_cmd, {**mode_env, **latest_env_base}),
            ("latest", "r2", latest_cmd, {**mode_env, **latest_env_base}),
            ("off", "r2", off_cmd, {**mode_env, **off_env_base}),
        ]
        runs = {"off": [], "latest": []}
        for arm, rep_tag, cmd, env_map in abba_seq:
            res = run_worker(cmd, env_map, f"{args.binding}/{mode}/{arm}/{rep_tag}")
            runs[arm].append(res)

        digests = {r["labels_sha256"] for arm in ("off", "latest") for r in runs[arm]}
        counts_set = {
            json.dumps(r["counts"], sort_keys=True)
            for arm in ("off", "latest")
            for r in runs[arm]
        }
        arm_parity = len(digests) == 1 and len(counts_set) == 1
        digest_val = next(iter(digests))
        counts_val = runs["off"][0]["counts"]

        if ref_digest is None:
            ref_digest = digest_val
            ref_counts = counts_val
        cross_mode_parity = (
            arm_parity
            and digest_val == ref_digest
            and json.dumps(counts_val, sort_keys=True) == json.dumps(ref_counts, sort_keys=True)
        )
        if not cross_mode_parity:
            all_modes_parity = False

        off_ms = statistics.mean(float(r["median_ms"]) for r in runs["off"])
        latest_ms = statistics.mean(float(r["median_ms"]) for r in runs["latest"])
        speedup = off_ms / latest_ms if latest_ms > 0 else 0.0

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
            "labels_sha256": digest_val,
            "counts": counts_val,
            "total_atoms": runs["off"][0].get("total_atoms", 0),
            "off_extra": runs["off"][0].get("extra", {}),
            "latest_extra": runs["latest"][0].get("extra", {}),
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

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if not all_modes_parity:
        sys.stderr.write(f"PARITY MISMATCH in {args.binding}!\n")
        return 1
    if eb_info["checked"] and not eb_info["clean"]:
        sys.stderr.write(f"eb-local check FAILED for {args.binding}: {eb_info['log']}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
