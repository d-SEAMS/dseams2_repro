#!/usr/bin/env python3
"""Check out the folded seams-core tip used by the Voronoi campaign.

The tip is the v10 series plus the absolute-path loader and the asv
checkout name. A checkout that is already that tip is left in place.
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
SPEED = VENDOR / "speed.mbox"


def read_pin(name: str) -> str:
    return (VENDOR / name).read_text().strip()


def git_env() -> dict[str, str]:
    """Identity that reproduces the vendored commits, with no credential URL."""
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_CONFIG_")
    }
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    env["GIT_CONFIG_SYSTEM"] = "/dev/null"
    env["GIT_AUTHOR_NAME"] = "Rohit Goswami"
    env["GIT_AUTHOR_EMAIL"] = "rgoswami@ieee.org"
    env["GIT_COMMITTER_NAME"] = "Rohit Goswami"
    env["GIT_COMMITTER_EMAIL"] = "rgoswami@ieee.org"
    return env


def run(cmd: list[str], cwd: Path | None = None) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, env=git_env())


def head(dest: Path) -> str | None:
    if not (dest / ".git").exists():
        return None
    probe = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=dest,
        capture_output=True,
        text=True,
        check=False,
        env=git_env(),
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
            "user.name=Rohit Goswami",
            "-c",
            "user.email=rgoswami@ieee.org",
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


def materialize_bundle(default: Path, cache: Path) -> Path | None:
    """The full bundle, joining part files when the kit stores them split."""
    if default.is_file():
        return default
    parts = sorted(default.parent.glob(default.name + ".part*"))
    if not parts:
        return None
    cache.mkdir(parents=True, exist_ok=True)
    joined = cache / default.name
    if not joined.is_file() or joined.stat().st_size == 0:
        with joined.open("wb") as output:
            for part in parts:
                output.write(part.read_bytes())
    return joined


def from_bundle(bundle: Path, dest: Path, tip: str, patch: Path) -> None:
    run(["git", "clone", str(bundle), str(dest)])
    series = subprocess.run(
        ["git", "rev-parse", "--verify", "refs/heads/fold/v10"],
        cwd=dest,
        capture_output=True,
        text=True,
        check=False,
        env=git_env(),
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
    if head(dest) != tip:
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
    local = os.environ.get("VORONOI_ENGINE_GIT", "")
    bundle = args.bundle
    if bundle is None and os.environ.get("VORONOI_FOLD_BUNDLE"):
        bundle = Path(os.environ["VORONOI_FOLD_BUNDLE"])
    elif bundle is None:
        bundle = materialize_bundle(DEFAULT_BUNDLE, dest.parent)
    if local and Path(local).joinpath(".git").exists():
        from_git(Path(local), dest, tip)
    elif bundle is not None and bundle.is_file():
        from_bundle(bundle, dest, tip, SPEED)
    else:
        from_github(dest, tip, SPEED)
    landed = head(dest)
    if landed != tip:
        raise SystemExit(f"checkout {landed} is not {tip}")
    print(f"staged {tip}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
