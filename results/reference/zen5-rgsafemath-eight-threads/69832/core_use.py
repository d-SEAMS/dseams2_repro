#!/usr/bin/env python3
"""Run a program on whole cores and record who else used them.

core_use.py pick COUNT SECONDS
    Print COUNT hardware threads of different cores. Every hardware thread of
    these cores belongs to the job. The cores that were used least during
    SECONDS come first.
core_use.py run CPUS RECORD NAME -- PROGRAM [ARGUMENT ...]
    Run PROGRAM on the hardware threads CPUS (a comma-separated list) and
    append one line of JSON to RECORD.

The record of a run holds seconds:
    wall     from start to end
    own      processor time of PROGRAM
    others   processor time of all other tasks on the cores, both hardware
             threads of each counted
    waited   time in which at least one thread of the job was ready and had no
             processor (the pressure "some" of the job's control group)
"""

import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

TICK = os.sysconf("SC_CLK_TCK")


def expand(text):
    cpus = set()
    for part in text.strip().split(","):
        low, _, high = part.partition("-")
        cpus.update(range(int(low), int(high or low) + 1))
    return cpus


def siblings(cpu):
    path = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
    return expand(path.read_text())


def busy():
    """Seconds that each hardware thread has spent on tasks and interrupts."""
    seconds = {}
    for line in Path("/proc/stat").read_text().splitlines():
        name, *fields = line.split()
        if name.startswith("cpu") and name != "cpu":
            user, nice, system, _idle, _iowait, irq, softirq, *_ = map(int, fields)
            seconds[int(name[3:])] = (user + nice + system + irq + softirq) / TICK
    return seconds


def waited():
    """Seconds in which a thread of the job waited for a processor."""
    group = Path("/proc/self/cgroup").read_text().strip().rpartition("::")[2]
    for line in Path(f"/sys/fs/cgroup{group}/cpu.pressure").read_text().splitlines():
        if line.startswith("some"):
            return int(line.rpartition("total=")[2]) / 1e6
    raise RuntimeError("the control group has no processor pressure")


def pick(count, seconds):
    allowed = os.sched_getaffinity(0)
    cores = [siblings(cpu) for cpu in sorted(allowed) if cpu == min(siblings(cpu))]
    cores = [core for core in cores if core <= allowed]
    before = busy()
    time.sleep(seconds)
    after = busy()
    used = sorted((sum(after[cpu] - before[cpu] for cpu in core), min(core)) for core in cores)
    for amount, cpu in used:
        print(f"core of cpu {cpu}: used {amount / seconds:.4f} of the time", file=sys.stderr)
    if len(used) < count:
        sys.exit(f"{len(used)} whole cores, {count} are needed")
    print(*sorted(cpu for _, cpu in used[:count]), sep=",")


def run(cpus, record, name, command):
    chosen = expand(cpus)
    cores = set().union(*(siblings(cpu) for cpu in chosen))
    row = {
        "run": name,
        "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cpus": sorted(chosen),
        "load": Path("/proc/loadavg").read_text().split()[:3],
    }
    before, waited_before, start = busy(), waited(), time.monotonic()
    status = subprocess.run(command, preexec_fn=lambda: os.sched_setaffinity(0, chosen)).returncode
    wall = time.monotonic() - start
    after, waited_after = busy(), waited()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    own = usage.ru_utime + usage.ru_stime
    row["wall"] = round(wall, 3)
    row["own"] = round(own, 3)
    row["others"] = round(sum(after[cpu] - before[cpu] for cpu in cores) - own, 3)
    row["waited"] = round(waited_after - waited_before, 6)
    row["status"] = status
    with open(record, "a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)
    sys.exit(status)


def main():
    match sys.argv[1:]:
        case ["pick", count, seconds]:
            pick(int(count), float(seconds))
        case ["run", cpus, record, name, "--", *command] if command:
            run(cpus, record, name, command)
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()
