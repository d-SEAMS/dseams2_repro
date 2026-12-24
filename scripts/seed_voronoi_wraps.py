#!/usr/bin/env python3
"""Place the folded subproject pins where Meson will use them.

linkcell, minimage and rgsafemath at the v10 pins are not fetched from
GitHub during the campaign. The v10 kit carries their bundles.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

PINS = {
    "linkcell": "a5f571345ffa85a7c383394ccefe58031610ebc9",
    "minimage": "56254212f6476b7ca000a5a5c358fc49c4ed7be3",
    "rgsafemath": "a98b65b66034f56f2edc02996b024c019c6d5009",
}
DEFAULT_KIT = Path("/cursor/stores/bot/handoff/dseams/voronoi-fold/v10")


def run(cmd: list[str], cwd: Path | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, check=True)


def bundle_for(kit: Path, name: str) -> Path | None:
    single = kit / f"{name}.bundle"
    if single.is_file():
        return single
    parts = sorted(kit.glob(f"{name}.bundle.part*"))
    if not parts:
        return None
    joined = kit / f"{name}.bundle"
    if not joined.is_file():
        with joined.open("wb") as output:
            for part in parts:
                output.write(part.read_bytes())
    return joined


def seed(engine: Path, kit: Path) -> None:
    for name, revision in PINS.items():
        dest = engine / "subprojects" / name
        if (dest / ".git").exists():
            probe = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=dest,
                capture_output=True,
                text=True,
                check=False,
            )
            if probe.returncode == 0 and probe.stdout.strip() == revision:
                print(f"already {name} {revision[:12]}")
                continue
        bundle = bundle_for(kit, name)
        if bundle is None:
            print(f"no bundle for {name}", file=sys.stderr)
            continue
        if dest.exists():
            subprocess.run(["rm", "-rf", str(dest)], check=True)
        run(["git", "clone", str(bundle), str(dest)])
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
        print(f"no fold kit at {kit}")
        return 0
    seed(args.engine.resolve(), kit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
