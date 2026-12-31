#!/usr/bin/env python3
"""Time programs on whole cores and record who else used these cores.

core_use.py run COUNT RECORD NAME -- PROGRAM [ARGUMENT ...]
    Run PROGRAM on one hardware thread of each of COUNT cores and append one
    line of JSON to RECORD. The line counts the threads of PROGRAM, which needs
    a look at it five times a second: this is not for timings, so it does not
    wait for quiet cores.
core_use.py rounds COUNT OUT ROUNDS SECONDS -- BUILD=SOURCES ...
    Time tests/bench_ozaki of every build with one thread and with COUNT
    threads until each has ROUNDS quiet runs. No run starts later than SECONDS
    after the start. OUT receives the report of every run and core_use.jsonl.

Slurm keeps its jobs apart, but not the tasks outside of it. The runs
therefore take only cores of which the job holds every hardware thread, and
each run takes those that were quiet in the second before it. A core with a
busy foreign task is left to that task.

The record of a run holds seconds:
    wall     from start to end
    own      processor time of the program
    others   processor time of all other tasks on the cores, both hardware
             threads of each counted
    waited   time in which at least one thread of the job was ready and had no
             processor (the pressure "some" of the job's control group). It
             contains the time in which threads of the program wait for each
             other.
A run is quiet when others stays within 2.5 % of the time of all hardware
threads of its cores. A run that is not quiet keeps its report and is repeated
after the runs that are still to do.
"""

import json
import os
import resource
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

CPU = Path("/sys/devices/system/cpu")
TICK = os.sysconf("SC_CLK_TCK")
OTHERS = 0.025


def expand(text):
    cpus = set()
    for part in text.strip().split(","):
        low, _, high = part.partition("-")
        cpus.update(range(int(low), int(high or low) + 1))
    return frozenset(cpus)


def cores_of_the_job():
    """The whole cores of the job. Those that share a cache with most come first."""
    allowed = os.sched_getaffinity(0)
    cores = {expand((CPU / f"cpu{cpu}/topology/thread_siblings_list").read_text()) for cpu in allowed}
    cache = {
        core: expand((CPU / f"cpu{min(core)}/cache/index3/shared_cpu_list").read_text())
        for core in cores
        if core <= allowed
    }
    size = Counter(cache.values())
    return sorted(cache, key=lambda core: (-size[cache[core]], min(cache[core]), min(core)))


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


def enough_cores(count):
    cores = cores_of_the_job()
    if len(cores) < count:
        sys.exit(f"the job has {len(cores)} whole cores, {count} are needed")
    return cores


def quiet_cores(count, end):
    """Wait for COUNT cores that others left alone for a second."""
    cores = enough_cores(count)
    while time.monotonic() < end:
        before, start = busy(), time.monotonic()
        time.sleep(1)
        after, seconds = busy(), time.monotonic() - start
        quiet = [
            core
            for core in cores
            if sum(after[cpu] - before[cpu] for cpu in core) <= OTHERS * seconds * len(core)
        ]
        if len(quiet) >= count:
            return quiet[:count]
        time.sleep(1)
    return None


def threads_of(process):
    """Follow PROCESS to its end and return the largest number of its threads."""
    most = 0
    while process.poll() is None:
        for line in Path(f"/proc/{process.pid}/status").read_text().splitlines():
            if line.startswith("Threads:"):
                most = max(most, int(line.split()[1]))
        time.sleep(0.2)
    return most


def run(cores, record, name, command, *, count_threads=False, **settings):
    chosen = {min(core) for core in cores}
    hardware = frozenset().union(*cores)
    row = {
        "run": name,
        "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cpus": sorted(chosen),
        "load": Path("/proc/loadavg").read_text().split()[:3],
    }
    before, waited_before, own_before, start = busy(), waited(), children(), time.monotonic()
    process = subprocess.Popen(
        command, preexec_fn=lambda: os.sched_setaffinity(0, chosen), **settings
    )
    if count_threads:
        row["threads"] = threads_of(process)
    status = process.wait()
    wall = time.monotonic() - start
    after, waited_after, own = busy(), waited(), children() - own_before
    others = sum(after[cpu] - before[cpu] for cpu in hardware) - own
    row["wall"] = round(wall, 3)
    row["own"] = round(own, 3)
    row["others"] = round(others, 3)
    row["waited"] = round(waited_after - waited_before, 6)
    row["quiet"] = others <= OTHERS * wall * len(hardware)
    row["status"] = status
    with open(record, "a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)
    return row


def rounds(count, out, turns, seconds, builds):
    end = time.monotonic() + seconds
    record = out / "core_use.jsonl"
    todo = []
    for turn in range(turns):
        names = list(builds) if turn % 2 == 0 else list(reversed(builds))
        todo += [(name, threads) for threads in (1, count) for name in names]
    tries = Counter()
    while todo:
        name, threads = todo[0]
        cores = quiet_cores(threads, end)
        if cores is None:
            sys.exit(f"the time is over, {len(todo)} runs are left: {todo}")
        todo.pop(0)
        tries[name, threads] += 1
        label = f"{name}_t{threads}_r{tries[name, threads]}"
        sources = Path(builds[name])
        row = run(
            cores,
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
        case ["run", count, record, name, "--", *command] if command:
            cores = enough_cores(int(count))[: int(count)]
            sys.exit(run(cores, record, name, command, count_threads=True)["status"])
        case ["rounds", count, out, turns, seconds, "--", *builds] if builds:
            rounds(
                int(count),
                Path(out),
                int(turns),
                float(seconds),
                dict(build.split("=", 1) for build in builds),
            )
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()
