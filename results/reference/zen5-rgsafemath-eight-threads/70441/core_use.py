#!/usr/bin/env python3
"""Time programs on whole cores and record who else used these cores.

core_use.py pick COUNT SECONDS
    Print COUNT hardware threads of different cores. Every hardware thread of
    these cores belongs to the job. The cores that were used least during
    SECONDS come first.
core_use.py run CPUS RECORD NAME -- PROGRAM [ARGUMENT ...]
    Run PROGRAM on the hardware threads CPUS (a comma-separated list) and
    append one line of JSON to RECORD.
core_use.py rounds CPUS OUT ROUNDS SECONDS -- BUILD=SOURCES ...
    Time tests/bench_ozaki of every build with one thread and with one thread
    for each of CPUS until each has ROUNDS quiet runs. Runs start only while
    the cores are quiet and stop SECONDS after the start. OUT receives the
    report of every run and core_use.jsonl.

The record of a run holds seconds:
    wall     from start to end
    own      processor time of the program
    others   processor time of all other tasks on the cores, both hardware
             threads of each counted
    waited   time in which at least one thread of the job was ready and had no
             processor (the pressure "some" of the job's control group)
A run is quiet when others stays within 2.5 % of the time of all hardware
threads of its cores and waited within 1 % of wall. A run that is not quiet
keeps its report and is repeated after the runs that are still to do.
"""

import json
import os
import resource
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

TICK = os.sysconf("SC_CLK_TCK")
OTHERS = 0.025
WAITED = 0.01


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


def children():
    """Processor time of the ended children."""
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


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


def run(chosen, record, name, command, **settings):
    cores = set().union(*(siblings(cpu) for cpu in chosen))
    row = {
        "run": name,
        "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cpus": sorted(chosen),
        "load": Path("/proc/loadavg").read_text().split()[:3],
    }
    before, waited_before, own_before, start = busy(), waited(), children(), time.monotonic()
    status = subprocess.run(
        command, preexec_fn=lambda: os.sched_setaffinity(0, chosen), **settings
    ).returncode
    wall = time.monotonic() - start
    after, waited_after, own = busy(), waited(), children() - own_before
    others = sum(after[cpu] - before[cpu] for cpu in cores) - own
    late = waited_after - waited_before
    row["wall"] = round(wall, 3)
    row["own"] = round(own, 3)
    row["others"] = round(others, 3)
    row["waited"] = round(late, 6)
    row["quiet"] = others <= OTHERS * wall * len(cores) and late <= WAITED * wall
    row["status"] = status
    with open(record, "a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)
    return row


def wait_for_quiet(chosen, end):
    """Return whether the cores had a second with little use by others."""
    cores = set().union(*(siblings(cpu) for cpu in chosen))
    while time.monotonic() < end:
        before = busy()
        time.sleep(1)
        after = busy()
        if sum(after[cpu] - before[cpu] for cpu in cores) <= OTHERS * len(cores):
            return True
        time.sleep(4)
    return False


def rounds(cpus, out, count, seconds, builds):
    end = time.monotonic() + seconds
    record = out / "core_use.jsonl"
    record.write_text("")
    todo = []
    for turn in range(count):
        names = list(builds) if turn % 2 == 0 else list(reversed(builds))
        todo += [(name, threads) for threads in (1, len(cpus)) for name in names]
    tries = Counter()
    while todo:
        name, threads = todo[0]
        chosen = set(cpus[:threads])
        if not wait_for_quiet(set(cpus), end):
            sys.exit(f"the time is over, {len(todo)} runs are left: {todo}")
        todo.pop(0)
        tries[name, threads] += 1
        label = f"{name}_t{threads}_r{tries[name, threads]}"
        sources = Path(builds[name])
        row = run(
            chosen,
            record,
            label,
            [str(sources.parent / "build/tests/bench_ozaki"), str(out / f"{label}.json")],
            cwd=sources,
            env={**os.environ, "OMP_NUM_THREADS": str(threads)},
        )
        if row["status"]:
            sys.exit(f"{label} ended with status {row['status']}")
        if not row["quiet"]:
            todo.append((name, threads))


def main():
    match sys.argv[1:]:
        case ["pick", count, seconds]:
            pick(int(count), float(seconds))
        case ["run", cpus, record, name, "--", *command] if command:
            sys.exit(run(expand(cpus), record, name, command)["status"])
        case ["rounds", cpus, out, count, seconds, "--", *builds] if builds:
            rounds(
                sorted(expand(cpus)),
                Path(out),
                int(count),
                float(seconds),
                dict(build.split("=", 1) for build in builds),
            )
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()
