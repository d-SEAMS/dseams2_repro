#!/usr/bin/env python3
"""Worker for seams CLI feature check + CHILL+ corpus benchmark."""

from __future__ import annotations

import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
import time

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def probe_features(seams_bin: str, arm: str) -> dict:
    flag_used = "--features"
    env = {**os.environ, "NO_COLOR": "1"}
    # Support --capabilities if added in newer seams-core releases, else --features.
    proc = subprocess.run(
        [seams_bin, "--no-cite", "--capabilities"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    clean_out = ANSI_RE.sub("", proc.stdout)
    if proc.returncode == 0 and "rgsafemath" in clean_out.lower():
        flag_used = "--capabilities"
    else:
        proc = subprocess.run(
            [seams_bin, "--no-cite", "--features"],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        clean_out = ANSI_RE.sub("", proc.stdout)
    out_low = clean_out.lower()
    want_on = arm != "off"
    has_on = bool(re.search(r'"?rgsafemath"?\s*:\s*(enabled|true)\b', out_low))
    has_off = bool(re.search(r'"?rgsafemath"?\s*:\s*(disabled|false)\b', out_low))
    if want_on and not has_on:
        raise RuntimeError(f"Expected rgsafemath enabled in {seams_bin} ({flag_used}):\n{proc.stdout}")
    if not want_on and not has_off:
        raise RuntimeError(f"Expected rgsafemath disabled in {seams_bin} ({flag_used}):\n{proc.stdout}")
    return {"flag": flag_used, "rgsafemath_enabled": has_on}


def run_corpus_once(seams_bin: str, fixtures: list[tuple[str, int, int]]) -> dict:
    per_fixture = {}
    agg_counts: dict[str, int] = {}
    total_atoms = 0
    for path, nframes, atom_type in fixtures:
        proc = subprocess.run(
            [
                seams_bin,
                "--no-cite",
                "--format",
                "json",
                "--frame",
                "1",
                "--last",
                str(nframes),
                "chill-plus",
                path,
                "--cutoff",
                "3.5",
                "--type",
                str(atom_type),
                # Use OVITO CHILL+ rule so seams CLI dispatches through chill::applyChillPlus ->
                # chill::getCorrelPlus -> chill::classifyBonds (honors SEAMS_PRODUCT / SEAMS_SUM
                # via rgsafemath) rather than the fp64-only chillPlusFromCsr fast path.
                "--graph",
                "cutoff",
                "--rule",
                "ovito-chill+",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        rows = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
        if len(rows) != nframes:
            raise RuntimeError(f"Expected {nframes} JSON frames for {path}, got {len(rows)}")
        per_fixture[path] = rows
        for row in rows:
            if isinstance(row.get("counts"), dict):
                for k, v in row["counts"].items():
                    if isinstance(v, int) and k not in ("frame", "timestep", "nop"):
                        agg_counts[k] = agg_counts.get(k, 0) + v
                if isinstance(row.get("nop"), int):
                    total_atoms += row["nop"]
            elif isinstance(row.get("text"), str):
                tokens = row["text"].strip().split()
                for idx in range(0, len(tokens) - 1, 2):
                    k, raw_v = tokens[idx], tokens[idx + 1]
                    if raw_v.isdigit():
                        val = int(raw_v)
                        if k == "nop":
                            total_atoms += val
                        else:
                            agg_counts[k] = agg_counts.get(k, 0) + val
    canonical = json.dumps(per_fixture, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    return {"digest": digest, "counts": agg_counts, "total_atoms": total_atoms}


def main() -> int:
    if len(sys.argv) != 8:
        sys.stderr.write(
            "usage: worker_cli.py <seams_bin> <arm> <fix1> <n1> <fix2> <n2> <reps>\n"
        )
        return 2

    seams_bin = sys.argv[1]
    arm = sys.argv[2]
    fixtures = [
        (sys.argv[3], int(sys.argv[4]), 1),
        (sys.argv[5], int(sys.argv[6]), 1),
    ]
    reps = int(sys.argv[7])

    feat = probe_features(seams_bin, arm)
    ref = run_corpus_once(seams_bin, fixtures)  # untimed warmup
    times_ms = []
    for _ in range(reps):
        t0 = time.perf_counter()
        cur = run_corpus_once(seams_bin, fixtures)
        t1 = time.perf_counter()
        if cur["digest"] != ref["digest"]:
            raise RuntimeError("Non-deterministic CLI CHILL+ output within same run")
        times_ms.append((t1 - t0) * 1000.0)

    print(
        json.dumps(
            {
                "median_ms": statistics.median(times_ms),
                "mean_ms": statistics.mean(times_ms),
                "times_ms": times_ms,
                "total_atoms": ref["total_atoms"],
                "counts": ref["counts"],
                "labels_sha256": ref["digest"],
                "extra": feat,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
