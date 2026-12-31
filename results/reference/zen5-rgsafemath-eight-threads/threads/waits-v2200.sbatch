#!/bin/bash
#SBATCH --job-name=seams-waits
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=1000M
#SBATCH --time=00:09:00
#SBATCH --output=logs/seams-waits-%j.out
# Which threads wait in eight-thread calls of v2.20.0, by placement and wait
# policy. Usage: sbatch waits-v2200.sbatch, from seams-findings.
set -euo pipefail
shopt -s inherit_errexit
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
eval "$(.tools/bin/eb-local dev --pure --strict "${modules[@]}")"
unset OMP_PROC_BIND OMP_PLACES OMP_WAIT_POLICY OMP_NUM_THREADS GOMP_CPU_AFFINITY || true

cd "$tree/build"
includes=(-I../src/tests -I../src/src/include/internal -I../src/third_party/argum
  -I../src/subprojects/linkcell/include -I../src/subprojects/minimage/include
  -I../src/subprojects/rgsafemath/include -Isubprojects/linkcell -Isubprojects/minimage
  -Isubprojects/rgsafemath)
g++ "${includes[@]}" -std=c++20 -O1 -fopenmp -DSEAMS_HAS_OPENMP=1 -DSEAMS_HAS_LINKCELL=1 \
  -DSEAMS_HAS_MINIMAGE=1 -DSEAMS_HAS_RGSAFEMATH=1 "$base/waits/waits.cpp" -o "$work/waits" \
  -Lsrc -lyodaLib -Wl,-rpath,"$PWD/src" -Wl,-rpath,"$PWD/subprojects/linkcell" \
  -Wl,-rpath,"$PWD/subprojects/readcon-core" -Wl,-rpath,"$PWD/subprojects/readcon-db" \
  -Wl,--allow-shlib-undefined
ldd "$work/waits" | grep -E "gomp|omp|yoda" || true

cd "$tree/src"
echo "source: $(git log -1 --format='%H %s')"
echo "cpus: $(grep Cpus_allowed_list /proc/self/status | cut -f 2), load $(cut -d ' ' -f 1-3 /proc/loadavg)"
show() {
  local name=$1
  shift
  local words=()
  while [ "$1" != -- ]; do
    words+=("$1")
    shift
  done
  shift
  echo
  echo "=== $name: ${words[*]:-no variables} $* ==="
  env "${words[@]}" "$work/waits" "$@" > "$work/out.txt" 2>&1 || echo "status $?"
  grep -v '^  [a-z]' "$work/out.txt" || true
  grep '^  [a-z]' "$work/out.txt" > "$base/logs/seams-waits-$SLURM_JOB_ID-$name.txt" || true
}
bound=(OMP_PROC_BIND=close OMP_PLACES=threads)
show one-thread OMP_NUM_THREADS=1 --
show bound "${bound[@]}" OMP_NUM_THREADS=8 -- detail
show bound-reset "${bound[@]}" OMP_NUM_THREADS=8 -- reset detail
show bound-passive "${bound[@]}" OMP_NUM_THREADS=8 OMP_WAIT_POLICY=PASSIVE -- detail
show bound-passive-reset "${bound[@]}" OMP_NUM_THREADS=8 OMP_WAIT_POLICY=PASSIVE -- reset detail
show free OMP_NUM_THREADS=8 -- detail
show free-passive OMP_NUM_THREADS=8 OMP_WAIT_POLICY=PASSIVE -- detail
show no-pin OMP_NUM_THREADS=8 SEAMS_PIN=0 -- detail
show bound-again "${bound[@]}" OMP_NUM_THREADS=8 -- detail
echo "load $(cut -d ' ' -f 1-3 /proc/loadavg)"
