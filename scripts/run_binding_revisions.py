#!/usr/bin/env python3
"""Measure one binding in two release trees with an untimed glibc loader check."""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from run_binding_abba import run_worker
from summarize_binding_revisions import (
    BACKENDS,
    BACKEND_BY_VERSION,
    INTERFACES,
    ORDERS,
    PAIRS,
    add_comparison,
    checksums,
    process_median,
    read_record,
    shared_products,
)

SCRIPTS = Path(__file__).resolve().parent
BUILD = "build-rgsafemath-proof"
TRAJECTORIES = {
    "nucleation_three.lammpstrj": "24360775fe51fb24109dc50b457c7c7abad35c77ea159ed3b953e2c8f10ffdca",
    "cubic-real-7.fixture.lammpstrj": "badbf50dcb1da7472b77933e2df7d2432298c042e6ad7907d951895b64c79f75",
}
INITIALIZED = re.compile(
    r"calling init:\s+(.*/(?:lib(?:yodaLib|seams|seams_lang|linkcell_eh)|dseams_core)"
    r"\.so(?:\.[0-9.]+)?)\s*$",
    re.MULTILINE,
)


def check_loader(logs, arm, directory, lua):
    loaded = set()
    for log in logs.glob(f"{arm}.*"):
        for path in INITIALIZED.findall(log.read_text(errors="replace")):
            loaded.add(Path(path).resolve())
    root = directory.resolve()
    required = (
        ["dseams_core.so", "subprojects/linkcell/liblinkcell_eh.so"] if lua else ["libyodaLib.so"]
    )
    if not all((root / lib).resolve() in loaded for lib in required) or any(
        not path.is_relative_to(root) for path in loaded
    ):
        raise ValueError(f"{arm} expected {required} under {root}, observed {sorted(loaded)}")


def worker(name, version, source, candidate):
    build = source / BUILD
    prefix = build / "latest/prefix"
    lib = prefix / "lib"
    pc = (lib / "pkgconfig/seams.pc").read_text().splitlines()
    wrap = (source / "sources/seams-core/subprojects/rgsafemath.wrap").read_text().splitlines()
    backend = BACKEND_BY_VERSION[version]
    if f"Version: {version}" not in pc or f"revision = v{backend}" not in wrap:
        raise ValueError(f"expected seams {version} and rgsafemath {backend} in {source}")
    if backend == "0.9.0" and f"rgsafemath_version={backend}" not in pc:
        raise ValueError(f"unexpected rgsafemath installation in {lib}")
    extension = build / "bindings" / name / "latest"
    common = candidate / BUILD
    traj = candidate / "sources/seams-core/input/traj"
    nucleus, cubic = (traj / filename for filename in TRAJECTORIES)
    args = [nucleus, "3", "1", "5"]
    env = {
        "OMP_NUM_THREADS": "1",
        "OMP_PLACES": "cores",
        "OMP_PROC_BIND": "close",
        "OPENBLAS_NUM_THREADS": "1",
        "RAYON_NUM_THREADS": "1",
        "JULIA_NUM_THREADS": "1",
        "DSEAMS_NO_CITE": "1",
        "SEAMS_SUM": "repro",
        "LD_LIBRARY_PATH": os.pathsep.join(
            [str(lib), *filter(None, os.environ.get("LD_LIBRARY_PATH", "").split(os.pathsep))]
        ),
    }
    expected = lib
    if name == "cli":
        cmd = [
            sys.executable,
            SCRIPTS / "worker_cli.py",
            prefix / "bin/seams",
            "latest",
            nucleus,
            "3",
            cubic,
            "3",
            "5",
            "1",
        ]
    elif name == "python":
        cmd = [sys.executable, SCRIPTS / "worker_python.py", extension / "site", *args, "1"]
    elif name == "fortran":
        cmd = [extension / "worker_fortran", *args, "1"]
    elif name == "rust":
        cmd = [extension / "src/target/release/examples/worker_rust", *args, "1"]
    elif name == "r":
        cmd = ["Rscript", SCRIPTS / "worker_r.R", extension / "rlib", *args, "1"]
    elif name == "lua":
        module = source / "sources/yodaStruct"
        if f"version : '{version}'," not in (module / "meson.build").read_text():
            raise ValueError(f"unexpected Lua version in {module}")
        expected = extension / "build"
        env.update(LUA_PATH=f"{module}/lua/?.lua;;", LUA_CPATH=f"{expected}/?.so;;")
        cmd = [common / "bindings/lua/lua54-prefix/bin/lua5.4", SCRIPTS / "worker_lua.lua", *args]
    elif name == "julia":
        module = source / "sources/Dseams.jl"
        if f'version = "{version}"' not in (module / "Project.toml").read_text().splitlines():
            raise ValueError(f"unexpected Julia version in {module}")
        env.update(SEAMS_LIB=str(lib / "libseams.so"), SEAMS_LANG_LIB=str(lib / "libseams_lang.so"))
        cmd = [
            "julia",
            f"--project={common}/.julia-env",
            SCRIPTS / "worker_julia.jl",
            module,
            *args,
        ]
    else:
        raise ValueError(name)
    return list(map(str, cmd)), env, expected


def measure(name, order, roots, output, versions):
    ref = read_record(BACKENDS, f"bindings/{name}.json", checksums(BACKENDS))["modes"]["fp64"]
    workers = {
        arm: worker(name, versions[arm], tree, roots["b"]) for arm, tree in roots.items()
    }
    logs = output / "loaders" / order / name
    logs.mkdir(parents=True)
    for arm, (cmd, env, expected) in workers.items():
        trace = dict(env, SEAMS_PRODUCT="fp64", LD_DEBUG="libs", LD_DEBUG_OUTPUT=str(logs / arm))
        record = run_worker(cmd, trace, f"{name}/{arm}/probe")
        process_median(record, ref, name, arm, versions)
        check_loader(logs, arm, expected, name == "lua")

    report = {}
    products = shared_products(versions)
    for product in products if order == "abba" else reversed(products):
        records = []
        times = {"a": [], "b": []}
        for i, arm in enumerate(order):
            cmd, env, _ = workers[arm]
            record = run_worker(cmd, dict(env, SEAMS_PRODUCT=product), f"{name}/{product}/{i}")
            times[arm].append(process_median(record, ref, name, arm, versions))
            records.append(record)
        ratio = sum(times["a"]) / sum(times["b"])
        report[product] = {order: records, "ratio": ratio, "versions": versions}
        print(f"{order} {name} {product} {ratio:.6f}", flush=True)
    directory = output / order
    directory.mkdir(exist_ok=True)
    with (directory / f"{name}.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("interface", choices=INTERFACES)
    parser.add_argument("order", choices=ORDERS)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    add_comparison(parser)
    args = parser.parse_args()
    roots = {"a": args.baseline.resolve(), "b": args.candidate.resolve()}
    for name, digest in TRAJECTORIES.items():
        path = roots["b"] / "sources/seams-core/input/traj" / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"unexpected trajectory {path}")
    measure(args.interface, args.order, roots, args.output.resolve(), PAIRS[args.comparison])


if __name__ == "__main__":
    main()
