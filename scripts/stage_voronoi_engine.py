#!/usr/bin/env python3
"""Check out the seams-core landing tip used by the Voronoi campaign.

The tip is the landing series on seams-core main.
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
VENDOR = PAPER / "vendor" / "voronoi-land"
DEFAULT_BUNDLE = Path(
    "/cursor/stores/bot/handoff/dseams/voronoi-land/v21-nix/kit.bundle"
)
GITHUB = "https://github.com/d-SEAMS/seams-core.git"
SERIES = VENDOR / "series.mbox"
# The base arm of the engine campaign: voronoi_base in its Snakefile.
BASE_ARM = "4e0691d99f901c6e4b286ccb03593c8b38740272"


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


def from_bundle(bundle: Path, dest: Path, tip: str) -> None:
    dest.mkdir(parents=True)
    run(["git", "init", "-q", str(dest)])
    run(["git", "remote", "add", "origin", GITHUB], cwd=dest)
    run(["git", "fetch", "--depth=1", "origin", read_pin("BASE")], cwd=dest)
    run(["git", "checkout", "--detach", "FETCH_HEAD"], cwd=dest)
    # A bundle can start from a later base than the vendored series.
    # Git refuses it then, and the series below still reaches the tip.
    subprocess.run(
        ["git", "fetch", str(bundle), "+refs/heads/*:refs/landing/*"],
        cwd=dest,
        check=False,
        env=git_env(),
    )
    present = subprocess.run(
        ["git", "cat-file", "-e", f"{tip}^{{commit}}"],
        cwd=dest,
        capture_output=True,
        check=False,
        env=git_env(),
    )
    if present.returncode != 0:
        run(["git", "checkout", "--detach", read_pin("BASE")], cwd=dest)
        # Fetch the base arm before git am rewrites the shallow file.
        fetch_base_arm(dest)
        am(dest, SERIES)
        return
    run(["git", "checkout", "--detach", tip], cwd=dest)


def from_github(dest: Path, tip: str) -> None:
    dest.mkdir(parents=True)
    run(["git", "init", "-q", str(dest)])
    run(["git", "remote", "add", "origin", GITHUB], cwd=dest)
    run(["git", "fetch", "--depth=1", "origin", read_pin("BASE")], cwd=dest)
    run(["git", "checkout", "--detach", "FETCH_HEAD"], cwd=dest)
    # Fetch the base arm before git am rewrites the shallow file.
    fetch_base_arm(dest)
    am(dest, SERIES)
    if head(dest) != tip:
        raise SystemExit(f"series.mbox landed on {head(dest)}, not {tip}")


def fetch_base_arm(dest: Path) -> None:
    """The campaign adds a worktree of this commit; a shallow stage lacks it."""
    probe = subprocess.run(
        ["git", "cat-file", "-e", f"{BASE_ARM}^{{commit}}"],
        cwd=dest,
        capture_output=True,
        check=False,
        env=git_env(),
    )
    if probe.returncode != 0:
        # git am can rewrite .git/shallow. A fetch right after it can fail
        # once with "shallow file has changed since we read it".
        for _ in range(3):
            done = subprocess.run(
                ["git", "fetch", "--depth=1", GITHUB, BASE_ARM],
                cwd=dest,
                env=git_env(),
            )
            if done.returncode == 0:
                return
        raise SystemExit(f"could not fetch base arm {BASE_ARM}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, default=None)
    args = parser.parse_args()
    tip = read_pin("TIP")
    dest = args.dest.resolve()
    if head(dest) == tip:
        fetch_base_arm(dest)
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
        from_bundle(bundle, dest, tip)
    else:
        from_github(dest, tip)
    landed = head(dest)
    if landed != tip:
        raise SystemExit(f"checkout {landed} is not {tip}")
    fetch_base_arm(dest)
    print(f"staged {tip}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
