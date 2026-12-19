#!/usr/bin/env python3
"""Worker for PydSEAMSlib (Python) CHILL+ parity & timing benchmark."""

from __future__ import annotations

import hashlib
import json
import statistics
import sys
import time

import numpy as np


def main() -> int:
    if len(sys.argv) != 7:
        sys.stderr.write(
            "usage: worker_python.py <site_dir> <fixture> <nframes> <atom_type> <reps> <threads>\n"
        )
        return 2

    site_dir = sys.argv[1]
    fixture = sys.argv[2]
    nframes = int(sys.argv[3])
    atom_type = int(sys.argv[4])
    reps = int(sys.argv[5])
    threads = int(sys.argv[6])

    sys.path.insert(0, site_dir)
    import pydseams  # noqa: PLC0415

    pydseams.set_num_threads(threads)
    frames = [
        pydseams.read(fixture, frame=f, atom_type=atom_type, cutoff=3.5)
        for f in range(1, nframes + 1)
    ]

    def run_once():
        h = hashlib.sha256()
        agg: dict[str, int] = {}
        total_atoms = 0
        for fr in frames:
            # Use OVITO rule so PydSEAMSlib dispatches through chill::applyChillPlus ->
            # chill::getCorrelPlus -> chill::classifyBonds (honors SEAMS_PRODUCT / SEAMS_SUM
            # via rgsafemath) rather than the fp64-only chillPlusFromCsr fast path.
            counts = fr.chill_plus(graph="cutoff", rule="ovito")
            labels = np.asarray(fr.ice_labels, dtype=np.int32)
            h.update(labels.tobytes())
            total_atoms += int(labels.size)
            for k, v in counts.items():
                agg[str(k)] = agg.get(str(k), 0) + int(v)
        return h.hexdigest(), agg, total_atoms

    ref_digest, ref_counts, total_atoms = run_once()  # untimed warmup
    times_ms = []
    for _ in range(reps):
        t0 = time.perf_counter()
        cur_digest, _, _ = run_once()
        t1 = time.perf_counter()
        if cur_digest != ref_digest:
            raise RuntimeError("Non-deterministic Python CHILL+ output")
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
                "extra": {"pydseams_version": getattr(pydseams, "__version__", "unknown")},
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
