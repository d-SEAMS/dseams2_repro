#!/usr/bin/env python3
"""Snakemake cluster-generic Slurm submit helper for rg.terra.

Why this exists:
  rg.terra runs Slurm 26.05.5 with AccountingStorageType=accounting_storage/none
  (sacct disabled) and MinJobAge=30s (slurmctld purges finished jobs from squeue
  30s after completion). snakemake-executor-plugin-slurm 2.8.0 hardcodes
  max_sleep_time=180s in check_active_jobs() and treats jobs missing from squeue
  as still running forever, causing stalls whenever a job runs >45s and finishes
  between polls.

This helper submits real Slurm jobs via sbatch and atomically records each job's
exit code under .snakemake/slurm_status/<jobid>.rc so slurm_status.py can report
success/failed accurately even if slurmctld purges the job after MinJobAge=30s.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys
import time
import uuid
from pathlib import Path


def sanitize(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_") or "job"


def main() -> int:
    parser = argparse.ArgumentParser(description="Submit a Snakemake jobscript to Slurm")
    parser.add_argument("--partition", default="cpu")
    parser.add_argument("--mem-mb", type=int, default=3584)
    parser.add_argument("--runtime", type=int, default=30)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--rule", default="smk")
    parser.add_argument("jobscript", help="Path to Snakemake-generated jobscript")
    args = parser.parse_args()

    workdir = Path.cwd().resolve()
    jobscript = Path(args.jobscript).resolve()
    rule_clean = sanitize(args.rule)

    log_dir = workdir / ".snakemake" / "slurm_logs" / f"rule_{rule_clean}"
    status_dir = workdir / ".snakemake" / "slurm_status"
    log_dir.mkdir(parents=True, exist_ok=True)
    status_dir.mkdir(parents=True, exist_ok=True)

    # Wrapper runs the Snakemake jobscript and atomically persists its exit code
    # keyed by SLURM_JOB_ID so MinJobAge=30 eviction can never lose job status.
    wrapper_path = status_dir / f"wrap_{rule_clean}_{uuid.uuid4().hex[:12]}.sh"
    wrapper_body = f"""#!/usr/bin/env bash
set +e
cd {shlex.quote(str(workdir))}
bash {shlex.quote(str(jobscript))}
rc=$?
tmp={shlex.quote(str(status_dir))}/"${{SLURM_JOB_ID}}.rc.tmp"
dst={shlex.quote(str(status_dir))}/"${{SLURM_JOB_ID}}.rc"
printf '%d\\n' "$rc" > "$tmp"
mv -f "$tmp" "$dst"
rm -f {shlex.quote(str(wrapper_path))}
exit "$rc"
"""
    wrapper_path.write_text(wrapper_body, encoding="utf-8")
    os.chmod(wrapper_path, 0o755)

    job_name = f"smk-{rule_clean}"[:60]
    sbatch_cmd = [
        "sbatch",
        "--parsable",
        "--partition",
        str(args.partition),
        "--ntasks",
        "1",
        "--cpus-per-task",
        str(max(1, args.threads)),
        "--mem",
        f"{max(256, args.mem_mb)}M",
        "--time",
        str(max(1, args.runtime)),
        "--job-name",
        job_name,
        "--chdir",
        str(workdir),
        "--output",
        str(log_dir / "%j.log"),
        str(wrapper_path),
    ]

    proc = subprocess.run(sbatch_cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        wrapper_path.unlink(missing_ok=True)
        sys.stderr.write(
            f"slurm_submit.py: sbatch failed (rc={proc.returncode}): {proc.stderr}\n"
        )
        return proc.returncode

    jobid = proc.stdout.strip().split(";")[0].strip()
    if not jobid.isdigit():
        sys.stderr.write(f"slurm_submit.py: unexpected sbatch output: {proc.stdout!r}\n")
        return 1

    # Record submission timestamp so slurm_status.py knows whether an absent job
    # is freshly queued (<15s) or already evicted after completion/kill.
    (status_dir / f"{jobid}.submitted").write_text(f"{time.time():.3f}\n", encoding="utf-8")
    print(jobid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
