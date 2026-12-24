#!/usr/bin/env python3
"""Check out the folded seams-core tip used by the Voronoi campaign.

The tip is the v10 series plus the Open Visualization Tool loader fix.
A checkout that is already that tip is left in place.
Otherwise the script clones a local repository, a bundle, or the
public base and applies the vendored series.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
VENDOR = PAPER / "vendor" / "voronoi-fold-v10"
DEFAULT_BUNDLE = Path(
    "/cursor/stores/bot/handoff/dseams/voronoi-fold/v10/kit-full.bundle"
)
GITHUB = "https://github.com/d-SEAMS/seams-core.git"


def read_pin(name: str) -> str:
    return (VENDOR / name).read_text().strip()


def run(cmd: list[str], cwd: Path | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, check=True)


def head(dest: Path) -> str | None:
    if not (dest / ".git").exists():
        return None
    probe = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=dest,
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode != 0:
        return None
    return probe.stdout.strip()


def am(dest: Path, patch: Path) -> None:
    run(
        [
            "git",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
            "am",
            "--committer-date-is-author-date",
            str(patch),
        ],
        cwd=dest,
    )


def from_git(source: Path, dest: Path, tip: str) -> None:
    run(["git", "clone", "--shared", str(source), str(dest)])
    run(["git", "checkout", "--detach", tip], cwd=dest)


def from_bundle(bundle: Path, dest: Path, tip: str, patch: Path) -> None:
    run(["git", "clone", str(bundle), str(dest)])
    series = subprocess.run(
        ["git", "rev-parse", "--verify", "refs/heads/fold/v10"],
        cwd=dest,
        capture_output=True,
        text=True,
        check=False,
    )
    if series.returncode == 0:
        run(["git", "checkout", "--detach", "fold/v10"], cwd=dest)
    else:
        run(["git", "checkout", "--detach", read_pin("SERIES_TIP")], cwd=dest)
    if head(dest) != tip:
        am(dest, patch)


def from_github(dest: Path, tip: str, patch: Path) -> None:
    dest.mkdir(parents=True)
    run(["git", "init", "-q", str(dest)])
    run(["git", "remote", "add", "origin", GITHUB], cwd=dest)
    run(["git", "fetch", "--depth=1", "origin", read_pin("BASE")], cwd=dest)
    run(["git", "checkout", "--detach", "FETCH_HEAD"], cwd=dest)
    am(dest, VENDOR / "series.mbox")
    if head(dest) != read_pin("SERIES_TIP"):
        raise SystemExit(
            f"series.mbox landed on {head(dest)}, not {read_pin('SERIES_TIP')}"
        )
    am(dest, patch)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, default=None)
    args = parser.parse_args()
    tip = read_pin("TIP")
    dest = args.dest.resolve()
    if head(dest) == tip:
        print(f"already {tip}")
        return 0
    if dest.exists():
        raise SystemExit(f"{dest} exists and is not {tip}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    patch = VENDOR / "0001-load-qt-for-the-open-visualization-tool.patch"
    local = os.environ.get("VORONOI_ENGINE_GIT", "")
    bundle = args.bundle
    if bundle is None and os.environ.get("VORONOI_FOLD_BUNDLE"):
        bundle = Path(os.environ["VORONOI_FOLD_BUNDLE"])
    elif bundle is None and DEFAULT_BUNDLE.is_file():
        bundle = DEFAULT_BUNDLE
    if local and Path(local).joinpath(".git").exists():
        from_git(Path(local), dest, tip)
    elif bundle is not None and bundle.is_file():
        from_bundle(bundle, dest, tip, patch)
    else:
        from_github(dest, tip, patch)
    landed = head(dest)
    if landed != tip:
        raise SystemExit(f"checkout {landed} is not {tip}")
    print(f"staged {tip}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
