#!/usr/bin/env python3
"""Profile seams_voronoi_find and the facet weights on three systems.

The build is release optimisation with frame pointers and debug info.
A SIGPROF sampler walks those frames on one thread.
seams_voronoi_find runs with no weight cutoff.
A second pass adds voronoiFacetWeights at the head-to-head cutoff.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
# The host loader finds an older libm before the compiler's libgfortran.
# The European Environment loader matches that compiler and leaves
# LD_LIBRARY_PATH unset.
EESSI_LOADER = Path(
    "/cvmfs/software.eessi.io/versions/2026.06/compat/linux/x86_64/lib64/ld-linux-x86-64.so.2"
)
# Same cutoff the head-to-head uses for voronoiFacetWeights.
WEIGHT_CUTOFF = 3.5
# Trajectory, stride, kept frames, repetitions. The repetitions keep the
# kernel on the CPU long enough for a 1 kHz sample.
SYSTEMS = {
    "water_320": ("dump-320.lammpstrj", 1, 8, 2),
    "monolayer": ("dump-6-320-310.lammpstrj", 100, 8, 2),
    "dump_bcc": ("dump-bcc.lammpstrj", 1, 60, 4),
}
TOP = 12


def child_env() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("LD_LIBRARY_PATH", None)
    env["OMP_NUM_THREADS"] = "1"
    env["OMP_DYNAMIC"] = "FALSE"
    env["OMP_PROC_BIND"] = "true"
    env["RAYON_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    return env


def run(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, env=env)


def pixi(paper: Path) -> list[str]:
    return ["pixi", "run", "--manifest-path", str(paper / "pixi.toml")]


def ensure_build(engine: Path, paper: Path) -> Path:
    binary = engine / "bbdir-profile" / "bench" / "seams_voronoi_frames"
    if binary.is_file():
        return binary
    env = child_env()
    prefix = pixi(paper)
    run(
        prefix
        + [
            "meson",
            "setup",
            "bbdir-profile",
            ".",
            "-Dbuildtype=release",
            "-Doptimization=3",
            "-Ddebug=true",
            "-Dcpp_args=-fno-omit-frame-pointer",
            "-Dc_args=-fno-omit-frame-pointer",
        ],
        cwd=engine,
        env=env,
    )
    run(
        prefix
        + [
            "ninja",
            "-C",
            "bbdir-profile",
            "src/libyodaLib.so",
            "src/libseams.so",
            "bench/seams_voronoi_frames",
        ],
        cwd=engine,
        env=env,
    )
    if not binary.is_file():
        raise SystemExit(f"missing {binary}")
    return binary


def ensure_sampler(paper: Path, work: Path) -> Path:
    library = work / "libprof_sample.so"
    env = child_env()
    run(
        pixi(paper)
        + [
            "gcc",
            "-shared",
            "-fPIC",
            "-O2",
            "-fno-omit-frame-pointer",
            "-o",
            str(library),
            str(paper / "scripts" / "prof_sample.c"),
        ],
        env=env,
    )
    return library


def parse_maps(text: str) -> list[tuple[int, int, int, str]]:
    rows: list[tuple[int, int, int, str]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 6 or "r-x" not in parts[1]:
            continue
        start_s, end_s = parts[0].split("-")
        rows.append((int(start_s, 16), int(end_s, 16), int(parts[2], 16), parts[5]))
    return rows


def load_segments(path: str) -> list[tuple[int, int, int]]:
    """PT_LOAD rows as file offset, virtual address and file size."""
    try:
        blob = Path(path).read_bytes()
    except OSError:
        return []
    if blob[:4] != b"\x7fELF" or len(blob) < 64 or blob[4] != 2:
        return []
    phoff = struct.unpack_from("<Q", blob, 32)[0]
    phentsize = struct.unpack_from("<H", blob, 54)[0]
    phnum = struct.unpack_from("<H", blob, 56)[0]
    rows: list[tuple[int, int, int]] = []
    for index in range(phnum):
        base = phoff + index * phentsize
        if base + 40 > len(blob):
            break
        p_type, _flags = struct.unpack_from("<II", blob, base)
        p_offset, p_vaddr = struct.unpack_from("<QQ", blob, base + 8)
        _paddr, p_filesz = struct.unpack_from("<QQ", blob, base + 24)
        if p_type == 1:
            rows.append((p_offset, p_vaddr, p_filesz))
    return rows


_SEGMENTS: dict[str, list[tuple[int, int, int]]] = {}


def virtual_address(ip: int, start: int, offset: int, path: str) -> int:
    """ELF virtual address of a runtime instruction pointer."""
    if path not in _SEGMENTS:
        _SEGMENTS[path] = load_segments(path)
    file_off = offset + (ip - start)
    for p_offset, p_vaddr, p_filesz in _SEGMENTS[path]:
        if p_offset <= file_off < p_offset + p_filesz:
            return p_vaddr + (file_off - p_offset)
    return file_off


def locate(ip: int, maps: list[tuple[int, int, int, str]]) -> tuple[str, int] | None:
    for start, end, offset, path in maps:
        if start <= ip < end and path.startswith("/"):
            return path, virtual_address(ip, start, offset, path)
    return None


def symbolize(binary: str, addresses: list[int]) -> dict[int, list[tuple[str, str]]]:
    """Innermost inline first. Each address block from addr2line starts with 0x."""
    if not addresses:
        return {}
    tool = shutil.which("addr2line") or "addr2line"
    display = [hex(item) for item in addresses]
    done = subprocess.run(
        [tool, "-a", "-f", "-C", "-i", "-e", binary, *display],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        return {}
    found: dict[int, list[tuple[str, str]]] = {}
    current: int | None = None
    pending: list[str] = []
    chain: list[tuple[str, str]] = []

    def flush() -> None:
        nonlocal pending, chain
        if len(pending) == 2:
            chain.append((pending[0], pending[1]))
        pending = []
        if current is not None:
            found[current] = chain.copy()

    for raw in done.stdout.splitlines():
        line = raw.strip()
        if re.fullmatch(r"0x[0-9a-fA-F]+", line):
            flush()
            current = int(line, 16)
            chain = []
            continue
        if current is None or not line:
            continue
        pending.append(line)
        if len(pending) == 2:
            chain.append((pending[0], pending[1]))
            pending = []
    flush()
    return found


def leaf_name(chain: list[tuple[str, str]]) -> tuple[str, str]:
    for name, place in chain:
        if name and name != "??":
            return name, place
    return "??", "??"


def load_capture(path: Path) -> tuple[list[tuple[int, int, int, str]], list[list[int]], int]:
    text = path.read_text(errors="replace")
    maps_text, _, rest = text.partition("endmaps\n")
    _, _, maps_body = maps_text.partition("maps\n")
    maps = parse_maps(maps_body)
    dropped = 0
    stacks: list[list[int]] = []
    for line in rest.splitlines():
        if line.startswith("dropped "):
            dropped = int(line.split()[1])
            continue
        if line.startswith("count ") or not line.strip():
            continue
        stacks.append([int(item, 16) for item in line.split()])
    return maps, stacks, dropped


def resolve_stacks(
    maps: list[tuple[int, int, int, str]], stacks: list[list[int]]
) -> list[list[tuple[str, str]]]:
    wanted: dict[str, set[int]] = {}
    located: list[list[tuple[str, int] | None]] = []
    for stack in stacks:
        row: list[tuple[str, int] | None] = []
        for ip in stack:
            hit = locate(ip, maps)
            row.append(hit)
            if hit is not None:
                wanted.setdefault(hit[0], set()).add(hit[1])
        located.append(row)
    chains: dict[tuple[str, int], list[tuple[str, str]]] = {}
    for binary, addresses in wanted.items():
        if not Path(binary).is_file():
            continue
        resolved = symbolize(binary, sorted(addresses))
        for address, chain in resolved.items():
            chains[(binary, address)] = chain
    frames: list[list[tuple[str, str]]] = []
    for row in located:
        pretty: list[tuple[str, str]] = []
        for hit in row:
            if hit is None:
                continue
            chain = chains.get(hit, [])
            if not chain:
                continue
            # Innermost inline first, then the outlined caller.
            pretty.extend(chain)
            pretty.append(("frame", hit[0]))
        frames.append(pretty)
    return frames


def interesting(name: str) -> bool:
    if name in {"??", "frame"}:
        return False
    skip = ("on_prof", "start_sampler", "__restore_rt", "clock_gettime", "addr2line")
    return not any(token in name for token in skip)


def short_name(name: str) -> str:
    """Function name without parameters or the anonymous-namespace prefix."""
    text = name.replace("(anonymous namespace)::", "")
    paren = text.find("(")
    if paren >= 0:
        text = text[:paren]
    head = text.strip()
    if len(head) > 68:
        head = head[:65] + "..."
    return head or "unknown"


def project_frame(name: str, place: str) -> bool:
    if "voronoi_qlm.cpp" in place or "seams_api.cpp" in place:
        return True
    return "linkcell" in place or "linkcell::" in name


def pick_leaf(named: list[tuple[str, str]]) -> tuple[str, str]:
    """The interrupted project function, not a standard-library helper."""
    for name, place in named:
        if project_frame(name, place):
            return name, place
    for name, place in named:
        if not name.startswith("std::") and "allocator" not in name:
            return name, place
    return named[0]


def tally(frames: list[list[tuple[str, str]]]) -> tuple[Counter[str], Counter[str], Counter[str]]:
    exclusive: Counter[str] = Counter()
    lines: Counter[str] = Counter()
    inclusive: Counter[str] = Counter()
    for frame in frames:
        named = [(name, place) for name, place in frame if interesting(name)]
        if not named:
            exclusive["(unresolved)"] += 1
            continue
        name, place = pick_leaf(named)
        exclusive[short_name(name)] += 1
        file_line = place.rsplit("/", 1)[-1]
        lines[f"{short_name(name)} {file_line}"] += 1
        seen: set[str] = set()
        for item, item_place in named:
            if not project_frame(item, item_place) and item.startswith("std::"):
                continue
            label = short_name(item)
            if label not in seen:
                inclusive[label] += 1
                seen.add(label)
    return exclusive, lines, inclusive


def percent(count: int, total: int) -> str:
    if total <= 0:
        return "0"
    return f"{100.0 * count / total:.1f}"


def table(title: str, counts: Counter[str], total: int) -> list[str]:
    lines = [title, ""]
    lines.append("| share | samples | frame |")
    lines.append("| --- | --- | --- |")
    for name, count in counts.most_common(TOP):
        label = name.replace("|", "/")
        if len(label) > 64:
            label = label[:61] + "..."
        lines.append(f"| {percent(count, total)} | {count} | {label} |")
    lines.append("")
    return lines


def extract_frames(src: Path, dest: Path, stride: int, limit: int) -> None:
    """Write the frames the bench would keep, so a large stride is not parsed."""
    kept = 0
    seen = 0
    buf: list[str] = []
    with src.open() as incoming, dest.open("w") as out:
        for line in incoming:
            if line.startswith("ITEM: TIMESTEP") and buf:
                if seen % stride == 0:
                    out.writelines(buf)
                    kept += 1
                    if kept >= limit:
                        return
                seen += 1
                buf = [line]
            else:
                buf.append(line)
        if buf and seen % stride == 0 and kept < limit:
            out.writelines(buf)


def profile_one(
    binary: Path,
    sampler: Path,
    dump: Path,
    stride: int,
    frames: int,
    reps: int,
    weights: float,
    capture: Path,
) -> str:
    env = child_env()
    env["PROF_SAMPLE_OUT"] = str(capture)
    env["LD_PRELOAD"] = str(sampler)
    command = []
    if EESSI_LOADER.is_file():
        command.append(str(EESSI_LOADER))
    command += [
        str(binary),
        str(dump),
        "--stride",
        str(stride),
        "--frames",
        str(frames),
        "--reps",
        str(reps),
    ]
    if weights > 0:
        command += ["--weights", str(weights)]
    done = subprocess.run(command, capture_output=True, text=True, env=env, check=False)
    if done.returncode != 0:
        raise SystemExit(done.stderr.strip() or f"profile exit {done.returncode}")
    return done.stdout


def write_report(out: Path, sections: list[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    text = "\n".join(sections).rstrip() + "\n"
    (out / "profile.md").write_text(text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--traj", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    engine = args.engine.resolve()
    paper = PAPER
    binary = ensure_build(engine, paper)
    work = args.out.resolve()
    work.mkdir(parents=True, exist_ok=True)
    sampler = ensure_sampler(paper, Path(tempfile.mkdtemp(prefix="voronoi-prof-")))
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=engine,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    sections = [
        "# Voronoi tip profile",
        "",
        f"Engine `{head}`.",
        "One pinned core and one thread.",
        "The sampler is SIGPROF every 1 ms of CPU time.",
        "Each sample is the interrupted instruction.",
        "addr2line recovers the inlined calls at that instruction.",
        "`LD_LIBRARY_PATH` stays unset.",
        "The find pass calls `seams_voronoi_find` only.",
        f"The weight pass also calls `voronoiFacetWeights` at {WEIGHT_CUTOFF}.",
        "",
    ]
    for name, (dump_name, stride, frames, reps) in SYSTEMS.items():
        dump = args.traj / dump_name
        if not dump.is_file():
            raise SystemExit(f"missing trajectory {dump}")
        if stride != 1:
            kept = work / f"{name}.lammpstrj"
            extract_frames(dump, kept, stride, frames)
            dump = kept
            stride = 1
        for mode, weights in (("find", 0.0), ("weights", WEIGHT_CUTOFF)):
            capture = work / f"{name}-{mode}.stacks"
            stdout = profile_one(binary, sampler, dump, stride, frames, reps, weights, capture)
            maps, stacks, dropped = load_capture(capture)
            resolved = resolve_stacks(maps, stacks)
            exclusive, lines, inclusive = tally(resolved)
            total = len(stacks)
            sections.append(f"## {name} {mode}")
            sections.append("")
            sections.append(f"Samples {total}. Dropped {dropped}.")
            for line in stdout.splitlines():
                if line.startswith("rep "):
                    sections.append(f"`{line}`")
            sections.append("")
            sections.extend(table("Exclusive frames", exclusive, total))
            sections.extend(table("Inclusive frames", inclusive, total))
            sections.extend(table("Exclusive lines", lines, total))
        if stride == 1 and dump.name.endswith(".lammpstrj") and dump.parent == work:
            dump.unlink(missing_ok=True)
    write_report(args.out, sections)
    print(f"wrote {args.out / 'profile.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
