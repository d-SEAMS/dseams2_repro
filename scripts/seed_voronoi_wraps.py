#!/usr/bin/env python3
"""Place the landing subproject pins where Meson will use them.

linkcell, minimage and rgsafemath at the landing pins may not yet be on
GitHub. The landing kit carries their bundles. A bundle that needs a
public base is fetched after that base is present.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PINS = {
    "linkcell": (
        "https://github.com/d-SEAMS/linkcell.git",
        "e2afe9f356c2feef6e69c22c6829adf5bb1a3962",
        "fed2b83d0c2c286695678a3a200818c0195564c8",
    ),
    "minimage": (
        "https://github.com/lode-org/minimage.git",
        "",
        "70e62d8eff4c10f13d9a8c990e35438686d27b23",
    ),
    "rgsafemath": (
        "https://github.com/OmniPotentRPC/rgsafemath.git",
        "",
        "1668f778a3b4ad9a3ccdaffd33dc35c0be95d65b",
    ),
}
DEFAULT_KIT = Path("/cursor/stores/bot/handoff/dseams/voronoi-land/v21-nix")


def run(
    cmd: list[str], cwd: Path | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, check=check, capture_output=True, text=True)


def bundle_for(kit: Path, name: str, cache: Path) -> Path | None:
    single = kit / f"{name}.bundle"
    if single.is_file():
        return single
    parts = sorted(kit.glob(f"{name}.bundle.part*"))
    if not parts:
        return None
    cache.mkdir(parents=True, exist_ok=True)
    joined = cache / f"{name}.bundle"
    with joined.open("wb") as output:
        for part in parts:
            output.write(part.read_bytes())
    return joined


def has_commit(dest: Path, revision: str) -> bool:
    probe = run(["git", "cat-file", "-e", f"{revision}^{{commit}}"], cwd=dest, check=False)
    return probe.returncode == 0


def seed(engine: Path, kit: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="voronoi-wraps-") as scratch:
        cache = Path(scratch)
        for name, (url, base, revision) in PINS.items():
            dest = engine / "subprojects" / name
            if (dest / ".git").exists() and has_commit(dest, revision):
                head = run(["git", "rev-parse", "HEAD"], cwd=dest).stdout.strip()
                if head == revision:
                    print(f"already {name} {revision[:12]}")
                    continue
            if dest.exists():
                run(["rm", "-rf", str(dest)])
            dest.mkdir(parents=True)
            run(["git", "init", "-q", str(dest)])
            run(["git", "remote", "add", "origin", url], cwd=dest)
            fetched = run(["git", "fetch", "--depth=1", "origin", revision], cwd=dest, check=False)
            if fetched.returncode != 0 or not has_commit(dest, revision):
                bundle = bundle_for(kit, name, cache)
                if bundle is None:
                    run(["rm", "-rf", str(dest)])
                    raise SystemExit(
                        f"{name} {revision} is not on {url} and {kit} has no {name}.bundle"
                    )
                if base:
                    run(["git", "fetch", "--depth=1", "origin", base], cwd=dest)
                run(["git", "fetch", str(bundle), "+refs/heads/*:refs/landing/*"], cwd=dest)
            run(["git", "checkout", "--detach", revision], cwd=dest)
            print(f"seeded {name} {revision[:12]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--kit", type=Path, default=None)
    args = parser.parse_args()
    kit = args.kit
    if kit is None and os.environ.get("VORONOI_FOLD_KIT"):
        kit = Path(os.environ["VORONOI_FOLD_KIT"])
    if kit is None:
        kit = DEFAULT_KIT
    if not kit.is_dir():
        kit = Path("/nonexistent-voronoi-land")
    seed(args.engine.resolve(), kit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
