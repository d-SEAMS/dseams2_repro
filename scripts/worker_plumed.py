#!/usr/bin/env python3
"""Worker for dseams-plumed (PLUMED driver DSEAMS_CAGES) parity & timing benchmark."""

from __future__ import annotations

import hashlib
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def read_dump_frames(path: Path, max_frames: int, atom_type: int = 1):
    frames = []
    with path.open(encoding="utf-8") as fh:
        while True:
            line = fh.readline()
            if not line:
                break
            if not line.startswith("ITEM: TIMESTEP"):
                continue
            fh.readline()
            fh.readline()
            natoms = int(fh.readline())
            box_head = fh.readline()
            bounds = [list(map(float, fh.readline().split())) for _ in range(3)]
            cols = fh.readline().split()[2:]
            ix = {c: i for i, c in enumerate(cols)}
            pos = []
            for _ in range(natoms):
                w = fh.readline().split()
                if int(w[ix["type"]]) != atom_type:
                    continue
                pos.append((float(w[ix["x"]]), float(w[ix["y"]]), float(w[ix["z"]])))
            tilt = "xy" in box_head
            lx = bounds[0][1] - bounds[0][0]
            ly = bounds[1][1] - bounds[1][0]
            lz = bounds[2][1] - bounds[2][0]
            if tilt:
                xy, xz, yz = bounds[0][2], bounds[1][2], bounds[2][2]
                lx -= max(0.0, xy, xz, xy + xz) - min(0.0, xy, xz, xy + xz)
                ly -= max(0.0, yz) - min(0.0, yz)
            else:
                xy = xz = yz = 0.0
            frames.append(((lx, ly, lz, xy, xz, yz), pos))
            if len(frames) >= max_frames:
                break
    return frames


def write_xyz(frames, path: Path) -> None:
    with path.open("w", encoding="utf-8") as out:
        for (lx, ly, lz, xy, xz, yz), pos in frames:
            out.write(f"{len(pos)}\n")
            out.write(f"{lx:.6f} 0 0 {xy:.6f} {ly:.6f} 0 {xz:.6f} {yz:.6f} {lz:.6f}\n")
            for x, y, z in pos:
                out.write(f"O {x:.6f} {y:.6f} {z:.6f}\n")


def parse_ice_colvar(path: Path) -> tuple[str, dict[str, int]]:
    header = []
    rows = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#! FIELDS"):
            header = line.split()[2:]
            continue
        if line.startswith("#"):
            continue
        rows.append(line.split())
    if not rows or not header:
        raise RuntimeError(f"Empty or malformed PLUMED ICE table: {path}")
    agg: dict[str, int] = {}
    for row in rows:
        for col, val in zip(header[1:], row[1:]):
            key = col.split(".", 1)[-1]
            agg[key] = agg.get(key, 0) + int(round(float(val)))
    canonical = json.dumps({"fields": header, "rows": rows}, sort_keys=True).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest(), agg


def main() -> int:
    if len(sys.argv) != 6:
        sys.stderr.write(
            "usage: worker_plumed.py <plumed_bin> <module_so> <fixture> <max_frames> <reps>\n"
        )
        return 2

    plumed_bin = sys.argv[1]
    module_so = str(Path(sys.argv[2]).resolve())
    fixture = Path(sys.argv[3]).resolve()
    max_frames = int(sys.argv[4])
    reps = int(sys.argv[5])

    frames = read_dump_frames(fixture, max_frames=max_frames, atom_type=1)
    natoms = len(frames[0][1])
    total_atoms = natoms * len(frames)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        traj_xyz = tmp / "traj.xyz"
        write_xyz(frames, traj_xyz)
        plumed_dat = tmp / "plumed.dat"
        ice_out = tmp / "ICE"
        plumed_dat.write_text(
            "\n".join(
                [
                    "UNITS LENGTH=A",
                    f"LOAD FILE={module_so}",
                    f"ice: DSEAMS_CAGES ATOMS=1-{natoms} CUTOFF=3.5 CANDIDATE=5.5 K=4 LENGTH_SCALE=1.0 COMPLETE",
                    "PRINT ARG=ice.nice,ice.nmax,ice.nclus,ice.nic,ice.nih,ice.nmixed,ice.chillice,ice.chillmax,ice.chillinterfacial,ice.sixrings STRIDE=1 FILE=ICE FMT=%8.0f",
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        def run_once():
            if ice_out.exists():
                ice_out.unlink()
            subprocess.run(
                [
                    plumed_bin,
                    "driver",
                    "--plumed",
                    str(plumed_dat),
                    "--ixyz",
                    str(traj_xyz),
                    "--length-units",
                    "A",
                    "--timestep",
                    "1.0",
                ],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=True,
            )
            return parse_ice_colvar(ice_out)

        ref_digest, ref_counts = run_once()  # untimed warmup
        if ref_counts.get("nice", 0) <= 0 or ref_counts.get("chillice", 0) <= 0:
            raise RuntimeError(f"Unexpected empty ice counts from PLUMED DSEAMS_CAGES: {ref_counts}")
        times_ms = []
        for _ in range(reps):
            t0 = time.perf_counter()
            cur_digest, _ = run_once()
            t1 = time.perf_counter()
            if cur_digest != ref_digest:
                raise RuntimeError("Non-deterministic PLUMED DSEAMS_CAGES output")
            times_ms.append((t1 - t0) * 1000.0)

    print(
        json.dumps(
            {
                "median_ms": statistics.median(times_ms),
                "mean_ms": statistics.mean(times_ms),
                "times_ms": times_ms,
                "total_atoms": total_atoms,
                "counts": ref_counts,
                "labels_sha256": ref_digest,
                "extra": {"frames": len(frames), "atoms_per_frame": natoms},
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
