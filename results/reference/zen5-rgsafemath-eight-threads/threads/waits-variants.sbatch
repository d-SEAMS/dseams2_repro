#!/bin/bash
#SBATCH --job-name=seams-waits
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=1000M
#SBATCH --time=00:10:00
#SBATCH --output=logs/seams-waits-%j.out
# Variants of lc_threads.cpp in the library of v2.20.0, run by waits.cpp.
# Usage: sbatch waits-variants.sbatch "VARIANT ..." "MODE ..." [ROUNDS]
set -euo pipefail
shopt -s inherit_errexit
variants=$1
modes=$2
rounds=${3:-2}
base=$SLURM_SUBMIT_DIR
repro=$base/dseams2_repro
tree=$repro/build-v2.20.0/latest
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
modules=(
  GCC/15.2.0 Eigen/3.4.1-GCCcore-15.2.0 Meson/1.10.2-GCCcore-15.2.0
  Ninja/1.13.2-GCCcore-15.2.0 Rust/1.95.0-GCCcore-15.2.0 CMake/4.4.5-GCCcore-15.2.0
  pkgconf/2.5.1-GCCcore-15.2.0 Catch2/3.14.0-GCCcore-15.2.0
)
cd "$repro"
export FPATH="${FPATH:-}"
eval "$(.tools/bin/eb-local dev --pure --strict "${modules[@]}" 2> /dev/null)" > /dev/null 2>&1
unset OMP_PROC_BIND OMP_PLACES OMP_WAIT_POLICY OMP_NUM_THREADS GOMP_CPU_AFFINITY || true

cd "$tree/build"
g++ -I../src/src/include/internal -I../src/third_party/argum -I../src/subprojects/linkcell/include \
  -I../src/subprojects/minimage/include -I../src/subprojects/rgsafemath/include \
  -Isubprojects/linkcell -Isubprojects/minimage -Isubprojects/rgsafemath -std=c++20 -O1 -fopenmp \
  -DSEAMS_HAS_OPENMP=1 -DSEAMS_HAS_LINKCELL=1 -DSEAMS_HAS_MINIMAGE=1 -DSEAMS_HAS_RGSAFEMATH=1 \
  "$base/waits/waits.cpp" -o "$work/waits" -rdynamic -ldl -Lsrc -lyodaLib -Wl,-rpath,"$PWD/src" \
  -Wl,-rpath,"$PWD/subprojects/linkcell" -Wl,-rpath,"$PWD/subprojects/readcon-core" \
  -Wl,-rpath,"$PWD/subprojects/readcon-db" -Wl,--allow-shlib-undefined
for variant in $variants; do
  mkdir "$work/$variant"
  [ "$variant" != v2200 ] || continue
  python3 - "$variant" "$base/waits/variants/$variant.cpp" "$work/$variant" > "$work/$variant/make.sh" << 'PY'
import json
import re
import shlex
import sys
from pathlib import Path

variant, source, out = sys.argv[1:]
row = next(r for r in json.loads(Path("compile_commands.json").read_text())
           if r["file"].endswith("src/lc_threads.cpp"))
words = shlex.split(row["command"])
words[words.index("-o") + 1] = f"{out}/lc_threads.o"
words[words.index("-c") + 1] = source
words[words.index("-MF") + 1] = f"{out}/lc_threads.d"
if Path(source).with_suffix(".hpp").exists():
    Path(out, "thread_team.hpp").write_text(Path(source).with_suffix(".hpp").read_text())
    words.insert(1, f"-I{out}")
print(shlex.join(words))
text = Path("build.ninja").read_text()
found = re.search(r"^build src/libyodaLib\.so: cpp_LINKER (.*?) \| .*\n((?: .*\n)+)", text, re.M)
inputs = found.group(1).replace("src/libyodaLib.so.p/lc_threads.cpp.o", f"{out}/lc_threads.o")
link = re.search(r"^ LINK_ARGS = (.*)$", found.group(2), re.M).group(1).replace("$$", "$").replace("$:", ":")
print(f"g++ -o {out}/libyodaLib.so {inputs} {link}")
PY
  bash -e "$work/$variant/make.sh"
  ls -l "$work/$variant/libyodaLib.so" | cut -d ' ' -f 5-
done
cd "$tree/src"
echo "cpus: $(grep Cpus_allowed_list /proc/self/status | cut -f 2), load $(cut -d ' ' -f 1-3 /proc/loadavg)"
for round in $(seq "$rounds"); do
  for mode in $modes; do
    case $mode in
      one) words=(OMP_NUM_THREADS=1) ;;
      bound) words=(OMP_NUM_THREADS=8 OMP_PROC_BIND=close OMP_PLACES=threads) ;;
      free) words=(OMP_NUM_THREADS=8) ;;
      free4) words=(OMP_NUM_THREADS=4) ;;
      passive) words=(OMP_NUM_THREADS=8 OMP_WAIT_POLICY=PASSIVE) ;;
      *) echo "unknown mode $mode"; exit 2 ;;
    esac
    for variant in $variants; do
      echo
      echo "=== $variant $mode round $round ==="
      preload=()
      [ "$variant" = v2200 ] || preload=(LD_PRELOAD="$work/$variant/libyodaLib.so")
      env "${words[@]}" SEAMS_PIN_TALLY=1 "${preload[@]}" "$work/waits" detail > "$work/out.txt" 2>&1 || echo "status $?"
      grep -vE '^  [a-z]|^ +[0-9]+ x |^masks' "$work/out.txt" || true
      grep -E '^  [a-z]|^ +[0-9]+ x ' "$work/out.txt" > "$base/logs/seams-waits-$SLURM_JOB_ID-$variant-$mode-$round.txt" || true
    done
  done
done
echo "load $(cut -d ' ' -f 1-3 /proc/loadavg)"
