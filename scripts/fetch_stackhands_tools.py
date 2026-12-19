#!/usr/bin/env python3
"""Materialize pinned stackhands static binaries with SHA-256 verification."""

from __future__ import annotations

from hashlib import file_digest
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

import yaml


def main() -> int:
    if len(sys.argv) != 4:
        sys.stderr.write(
            "usage: fetch_stackhands_tools.py <pins.yaml> <tools_dir> <stamp_file>\n"
        )
        return 2

    pins_path = Path(sys.argv[1])
    tools_dir = Path(sys.argv[2])
    stamp_path = Path(sys.argv[3])

    pins = yaml.safe_load(pins_path.read_text(encoding="utf-8"))
    arch = platform.machine()
    tools_dir.mkdir(parents=True, exist_ok=True)
    installed: list[str] = []

    for pin in pins["tools"]:
        if pin["arch"] != arch:
            continue
        url = f"{pins['base']}/{pin['asset']}"
        with tempfile.TemporaryDirectory() as tmp:
            dl_file = Path(tmp) / Path(pin["asset"]).name
            with urllib.request.urlopen(url) as got, open(dl_file, "wb") as out:
                shutil.copyfileobj(got, out)
            with open(dl_file, "rb") as fh:
                digest = file_digest(fh, "sha256").hexdigest()
            if digest != pin["sha256"]:
                raise RuntimeError(
                    f"{url}: SHA-256 {digest}, expected {pin['sha256']}"
                )
            if dl_file.name.endswith(".tar.xz"):
                with tarfile.open(dl_file) as tar:
                    tar.extractall(tmp, filter="data")
                exes = [
                    p
                    for p in Path(tmp).glob("*/*")
                    if p.is_file() and os.access(p, os.X_OK)
                ]
            else:
                exes = [dl_file.rename(Path(tmp) / pin["tool"])]
            for exe in exes:
                dest = tools_dir / exe.name
                shutil.copyfile(exe, f"{dest}.new")
                os.chmod(f"{dest}.new", 0o755)
                os.replace(f"{dest}.new", dest)
                installed.append(exe.name)

    if not installed:
        raise RuntimeError(f"{pins_path} pins no tool for {arch}")

    for name in sorted(installed):
        ran = subprocess.run(
            [str(tools_dir / name), "--version"],
            capture_output=True,
            text=True,
            check=False,
        )
        line = (ran.stdout.strip().splitlines() or [""])[0]
        print(line if line.startswith(f"{name} ") else f"{name} {line}".rstrip())
    print(f"stackhands tools: {tools_dir}")
    stamp_path.write_text("".join(f"{name}\n" for name in sorted(installed)), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
