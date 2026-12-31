#!/bin/bash
#SBATCH --job-name=seams-rgsm-xeon
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=48
#SBATCH --hint=nomultithread
#SBATCH --exclusive
#SBATCH --mem=60G
#SBATCH --time=00:50:00
#SBATCH --output=run-%j.out
# seams-core v2.18.2 without rgsafemath (off) and with rgsafemath 0.5.3 (on):
# bench_ozaki with one and with eight threads and bench_ring_ic, each in the
# order off, on, on, off. The node is allocated to this job alone. Submit it
# from the directory that is to hold the output.
set -euo pipefail
shopt -s inherit_errexit

PREPARED="$HOME/dseams_work/v2182"
UNPACKED="$HOME/dseams_work/seams-core/subprojects"
CHEMFILES="$HOME/dseams_work/seams-core/cmake/vendor/chemfiles-0.10.4.tar.gz"
OUT="$SLURM_SUBMIT_DIR/results-$SLURM_JOB_ID"
WORK="/scratch/users/$USER/$SLURM_JOB_ID"
mkdir -p "$OUT" "$WORK"
trap 'rm -rf "$WORK"' EXIT

if [ "$(type -t module || true)" = function ]; then
  module purge
fi
export CONDA_PREFIX="$HOME/dseams_work/seams-core/.pixi/envs/default"
export PATH="$HOME/.cargo/bin:$CONDA_PREFIX/bin:/usr/bin:/bin"
export CARGO_NET_OFFLINE=true TMPDIR="$WORK"

load() { cut -d' ' -f1-3 /proc/loadavg; }

echo "=== MACHINE ==="
echo "node: $(hostname -s)"
echo "job: $SLURM_JOB_ID, partition $SLURM_JOB_PARTITION, $SLURM_CPUS_ON_NODE logical CPUs, exclusive"
echo "date_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
lscpu | grep -E '^(Model name|Socket|Core|Thread|CPU\(s\)|NUMA node|CPU max MHz|L[123])'
grep -m 1 microcode /proc/cpuinfo || true
grep MemTotal /proc/meminfo
uname -sr
echo "governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)"
echo "no_turbo: $(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)"
echo "loadavg: $(load)"

echo "=== SOURCES ==="
# The nodes have no git. describe_sources.sh lists the checkouts on the login
# node. Here each copy has to stand on the commit of that list.
cat "$SLURM_SUBMIT_DIR/sources.txt"
cp -a "$PREPARED/seams-core" "$WORK/seams-core"
cd "$WORK/seams-core"
take() {
  # The checkout can hold links of the same names.
  rm -rf "subprojects/$2"
  cp -a "$1/$2" "subprojects/$2"
}
for name in linkcell rgsafemath; do take "$PREPARED" "$name"; done
for name in backward-cpp-1.6 Catch2-3.14.0 cxxopts-3.2.0 eigen-3.4.0 rang-3.2 packagecache \
  gpulite minimage readcon-core readcon-db vesin; do
  take "$UNPACKED" "$name"
done
for name in seams-core linkcell rgsafemath gpulite minimage readcon-core readcon-db vesin; do
  case $name in
    seams-core) head=.git/HEAD ;;
    *) head="subprojects/$name/.git/HEAD" ;;
  esac
  listed=$(awk -v name="$name" '$1 == name { print $3 }' "$SLURM_SUBMIT_DIR/sources.txt")
  if [ -z "$listed" ] || [ "$(cat "$head")" != "$listed" ]; then
    echo "$name: the copy is not at the listed commit" >&2
    exit 1
  fi
done
for name in linkcell rgsafemath; do
  (cd "subprojects/$name" && cargo metadata --offline --locked --format-version 1 > /dev/null)
done
# cmake/ChemfilesDep.cmake builds the patched chemfiles from this archive when
# it is present, and checks its SHA-256. The nodes have no network.
mkdir -p cmake/vendor
cp "$CHEMFILES" cmake/vendor/
echo "chemfiles archive: $(sha256sum cmake/vendor/chemfiles-0.10.4.tar.gz | cut -d' ' -f1)"
echo "patch: $(command -v patch), cmake: $(cmake --version | sed -n 1p)"

echo "=== TOOLCHAIN ==="
. scripts/strip_compiler_opt_flags.sh
rustc --version
cargo --version
"${CXX:-c++}" --version | sed -n 1p
echo "meson $(meson --version), ninja $(ninja --version)"
for record in "$CONDA_PREFIX"/conda-meta/{gxx_linux-64,gxx_impl_linux-64,libgomp,libstdcxx,binutils,libopenblas,libblas,eigen,mpfr,gmp}-[0-9]*.json; do
  if [ -e "$record" ]; then basename -s .json "$record"; fi
done
echo "CXXFLAGS=${CXXFLAGS:-}"
echo "RUSTFLAGS=${RUSTFLAGS:-}"

options=(
  --buildtype=release -Dwith_tests=true -Dwith_rgdesc=disabled
  -Dwith_lammps=disabled -Dwith_gromacs=disabled -Dwith_openmm=disabled
  -Dwith_plumed=disabled -Duse_vendored_chemfiles=enabled
)
echo "meson options: ${options[*]//$HOME/\$HOME}"

run_path() {
  echo "$PWD/build-$1/src:$PWD/build-$1/subprojects/linkcell:$PWD/build-$1/subprojects/rgsafemath:$PWD/build-$1/chemfiles-prefix/lib:$CONDA_PREFIX/lib"
}

for build in off on; do
  echo "=== BUILD $build ==="
  if [ "$build" = on ]; then feature=enabled; else feature=disabled; fi
  meson setup "build-$build" "${options[@]}" -Dwith_rgsafemath=$feature > "$OUT/setup-$build.txt" 2>&1 || {
    tail -n 60 "$OUT/setup-$build.txt"
    exit 1
  }
  grep -E '^ +(OpenMP|BLAS|Certified FP|rgsafemath|linkcell|minimage|with_rgsafemath|buildtype) *' "$OUT/setup-$build.txt" || true
  ninja -C "build-$build" -j 48 tests/test_ozaki tests/bench_ozaki tests/bench_ring_ic > "$OUT/ninja-$build.txt" 2>&1 || {
    tail -n 60 "$OUT/ninja-$build.txt"
    exit 1
  }
  tail -n 1 "$OUT/ninja-$build.txt"
  python3 - "build-$build/compile_commands.json" << 'PY'
import json
import shlex
import sys

for entry in json.load(open(sys.argv[1])):
    if entry["file"].endswith("src/bop.cpp"):
        words = shlex.split(entry["command"])
        flags = [w for w in words if w.startswith(("-O", "-std", "-m", "-f", "-g", "-DNDEBUG", "-DSEAMS", "-DEIGEN"))]
        print("src/bop.cpp:", " ".join(dict.fromkeys(flags)))
        break
PY
  LD_LIBRARY_PATH=$(run_path "$build") ldd "build-$build/tests/bench_ozaki" |
    sed -E "s/ \(0x[0-9a-f]+\)//; s#$PWD/##; s#$HOME#\$HOME#g; s/^[[:space:]]+//" |
    grep -E 'seams|linkcell|rgsafemath|gomp|blas|stdc' || true
done

echo "=== UNIT TESTS ==="
for build in off on; do
  meson test -C "build-$build" --no-rebuild -v ozaki > "$OUT/test-$build.txt" 2>&1 || {
    tail -n 60 "$OUT/test-$build.txt"
    exit 1
  }
  echo "$build: $(grep -E 'All tests passed' "$OUT/test-$build.txt" || echo 'no summary line')"
done

export OMP_PROC_BIND=close OMP_PLACES=cores
echo "=== BINDING, eight threads, not timed ==="
OMP_NUM_THREADS=8 OMP_DISPLAY_ENV=TRUE OMP_DISPLAY_AFFINITY=TRUE \
  OMP_AFFINITY_FORMAT='thread %n of %N on cpu %A' LD_LIBRARY_PATH=$(run_path on) \
  ./build-on/tests/bench_ring_ic 11 --threads 8 > "$OUT/binding.txt" 2>&1
grep -E "_OPENMP|OMP_(DYNAMIC|NUM_THREADS|PROC_BIND|PLACES|WAIT_POLICY)" "$OUT/binding.txt" || true
grep -E '^thread' "$OUT/binding.txt" | sort -u || true

for threads in 1 8; do
  echo "=== bench_ozaki, $threads thread(s) ==="
  for step in off:1 on:1 on:2 off:2; do
    build=${step%%:*}
    repeat=${step##*:}
    echo "$build repeat $repeat starts $(date -u +%H:%M:%S), loadavg $(load)"
    OMP_NUM_THREADS=$threads LD_LIBRARY_PATH=$(run_path "$build") \
      "./build-$build/tests/bench_ozaki" "$OUT/${build}_t${threads}_r${repeat}.json"
  done
done

echo "=== bench_ring_ic, one and eight threads ==="
: > "$OUT/ring_ic.txt"
for step in off:1 on:1 on:2 off:2; do
  build=${step%%:*}
  repeat=${step##*:}
  echo "$build repeat $repeat starts $(date -u +%H:%M:%S), loadavg $(load)"
  {
    echo ">>> bench_ring_ic ${build^^} $repeat"
    OMP_NUM_THREADS=8 LD_LIBRARY_PATH=$(run_path "$build") "./build-$build/tests/bench_ring_ic"
  } >> "$OUT/ring_ic.txt" 2>&1
done
grep -E '^(>>>|summary threads)' "$OUT/ring_ic.txt"

echo "=== FILES ==="
echo "loadavg: $(load)"
(cd "$OUT" && sha256sum ./*.json ring_ic.txt binding.txt)
echo "date_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "=== DONE ==="
